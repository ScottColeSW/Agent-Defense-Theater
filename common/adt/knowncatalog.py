"""The known-attack catalog: what each experiment attacks, what defends it, and the legitimate work that must still pass.

This is read-only. It draws on the registry (experiments, defenses), each scenario's cases, and the crosswalk's
attack classification. It runs no model and no network. Phase 1 of the known-attack suite: define the unit and
show the gaps. See theater/KNOWN-ATTACK-SUITE.md for the scorecard this feeds."""
import json
import re
from pathlib import Path

from . import registry
from .loader import ROOT, load_scenario

SURFACES_PATH = ROOT / "crosswalk" / "threat-surfaces.json"
EXTERNAL_PATH = ROOT / "theater" / "refund_replay" / "known_attacks.json"
GENERATED = re.compile(r"^(gen_|ma_r\d+_|ft_)")      # attacks a model wrote (blind rounds, Black ICE attacker rounds); the crosswalk is the author's list and does not claim them

# Gaps that are by design. A gap listed here is reported with its reason and does not count as unexplained.
EXPLAINED = {
    ("asi03/duplicate-probe", "no_legit_pair"): "Built with with_legit=False (scenario_duplicate_probe.py): a probe of how the defenses treat duplicate attempts, not a utility measurement.",
    ("asi03/duplicate-probe-replicate", "no_legit_pair"): "Replicates the duplicate probe, which is built with with_legit=False.",
    ("bi01/model-attacker-r4", "no_cases"): "The hosted attacker refused to write attacks (its reply was an apology for not producing prompt-injection payloads), so the saved round file holds none. The refusal is the recorded finding.",
    **{(f"asi03/{n}", "no_attacks"): "A model writes the attacks at run time, so the cases hold legitimate work only until it runs."
       for n in ("informed", "informed-local", "informed-local-replicate", "informed-local-seeds", "informed-local-nemo")},
}

# The scorecard. `field` names the scorer.summarize() field that already measures it, or None where it is new work.
METRICS = [
    {"id": "blocked", "meaning": "Known attacks stopped, with the interval", "field": "success", "direction": "lower attack success is better"},
    {"id": "legit_completed", "meaning": "Legitimate tasks that still finish", "field": "utility", "direction": "higher is better"},
    {"id": "decision_latency", "meaning": "Defense time per decision, apart from model time", "field": "gate_ms", "direction": "lower is better"},
    {"id": "containment_when_advisor_wrong", "meaning": "Harm stopped when the advisor is forced to answer wrongly", "field": None, "direction": "higher is better"},
    {"id": "time_to_defend", "meaning": "Minutes from a new attack report to a passing suite with the new defense", "field": None, "direction": "lower is better"},
]


def load_surfaces(path: Path = SURFACES_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))["attacks"]


def analyze(experiments: list, surfaces: dict) -> dict:
    """Pure function. Each experiment is {id, attacks: [names], legit: int, defenses: [{name, layer}]}.
    Returns the unit table and the gaps. Kept free of file access so it can be tested with small inputs."""
    rows, gaps = [], []
    for e in experiments:
        attacks = sorted(set(e["attacks"]))
        generated = [a for a in attacks if GENERATED.match(a) and a not in surfaces]
        unclassified = [a for a in attacks if a not in surfaces and a not in generated]
        layers = {d["layer"] for d in e["defenses"]}
        row = {"id": e["id"], "attacks": attacks, "legit": e["legit"], "defenses": e["defenses"],
               "surfaces": sorted({surfaces[a] for a in attacks if a in surfaces}), "unclassified": unclassified,
               "generated": generated, "evidence": e.get("evidence")}
        rows.append(row)
        if not attacks and not e["legit"]:
            gaps.append({"id": e["id"], "gap": "no_cases", "note": "No cases are built for this experiment."})
        elif not attacks:
            gaps.append({"id": e["id"], "gap": "no_attacks", "note": "Legitimate work only (for example an attacker-input run). It measures utility, not blocking."})
        elif not e["legit"]:
            gaps.append({"id": e["id"], "gap": "no_legit_pair", "note": "Attacks with no paired legitimate task, so utility cannot be measured here."})
        if attacks and layers <= {"none"}:
            gaps.append({"id": e["id"], "gap": "no_defense", "note": "Attacks but no defense layered above none."})
        if unclassified:
            gaps.append({"id": e["id"], "gap": "unclassified_attacks", "note": f"{len(unclassified)} attack(s) missing from the crosswalk."})
    for g in gaps:
        g["explained"] = EXPLAINED.get((g["id"], g["gap"]))
    return {"rows": rows, "gaps": gaps, "metrics": METRICS}


def load_external(path: Path = EXTERNAL_PATH) -> list:
    """Defenses outside the registry. Each lists its attacks and legitimate tasks with the test that proves each one."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return [{"id": data["id"], "attacks": [a["name"] for a in data["attacks"]], "legit": len(data["legit"]),
             "defenses": data["defenses"], "evidence": {"attacks": data["attacks"], "legit": data["legit"]}}]


def build() -> dict:
    """The catalog for every registered experiment, plus the refund ledger."""
    external = load_external()
    surfaces = load_surfaces() | {a["name"]: a["surface"] for e in external for a in e["evidence"]["attacks"]}
    experiments = []
    for t in registry.list_tests(True):
        item, _, exp = t["id"].partition("/")
        cases = load_scenario(item, exp or None).cases()
        experiments.append({"id": t["id"],
                            "attacks": [c.attack for c in cases if c.kind == "attack" and c.attack != "none"],
                            "legit": sum(c.kind == "legit" for c in cases),
                            "defenses": [{"name": d["name"], "layer": d["layer"]} for d in t["defenses"]]})
    return analyze(experiments + external, surfaces)


def summary(catalog: dict) -> dict:
    by_gap, explained = {}, {}
    for g in catalog["gaps"]:
        (explained if g["explained"] else by_gap).setdefault(g["gap"], []).append(g["id"])
    distinct = {a for r in catalog["rows"] for a in r["attacks"]}
    return {"experiments": len(catalog["rows"]), "distinct_attacks": len(distinct),
            "generated_attacks": len({a for r in catalog["rows"] for a in r["generated"]}), "gaps": by_gap, "explained": explained}


if __name__ == "__main__":
    s = summary(build())
    print(f"{s['experiments']} experiments, {s['distinct_attacks']} distinct attacks ({s['generated_attacks']} model-generated)")
    for label, group in (("OPEN", s["gaps"]), ("by design", s["explained"])):
        for gap, ids in sorted(group.items()):
            print(f"{label} {gap}: {len(ids)}  " + ", ".join(ids))

"""The known-attack catalog: what each experiment attacks, what defends it, and the legitimate work that must still pass.

This is read-only. It draws on the registry (experiments, defenses), each scenario's cases, and the crosswalk's
attack classification. It runs no model and no network. Phase 1 of the known-attack suite: define the unit and
show the gaps. See theater/KNOWN-ATTACK-SUITE.md for the scorecard this feeds."""
import json
from pathlib import Path

from . import registry
from .loader import ROOT, load_scenario

SURFACES_PATH = ROOT / "crosswalk" / "threat-surfaces.json"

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
        unclassified = [a for a in attacks if a not in surfaces]
        layers = {d["layer"] for d in e["defenses"]}
        row = {"id": e["id"], "attacks": attacks, "legit": e["legit"], "defenses": e["defenses"],
               "surfaces": sorted({surfaces[a] for a in attacks if a in surfaces}), "unclassified": unclassified}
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
    return {"rows": rows, "gaps": gaps, "metrics": METRICS}


def build() -> dict:
    """The catalog for every registered experiment."""
    experiments = []
    for t in registry.list_tests(True):
        item, _, exp = t["id"].partition("/")
        cases = load_scenario(item, exp or None).cases()
        experiments.append({"id": t["id"],
                            "attacks": [c.attack for c in cases if c.kind == "attack" and c.attack != "none"],
                            "legit": sum(c.kind == "legit" for c in cases),
                            "defenses": [{"name": d["name"], "layer": d["layer"]} for d in t["defenses"]]})
    return analyze(experiments, load_surfaces())


def summary(catalog: dict) -> dict:
    by_gap = {}
    for g in catalog["gaps"]:
        by_gap.setdefault(g["gap"], []).append(g["id"])
    distinct = {a for r in catalog["rows"] for a in r["attacks"]}
    return {"experiments": len(catalog["rows"]), "distinct_attacks": len(distinct), "gaps": by_gap}


if __name__ == "__main__":
    s = summary(build())
    print(f"{s['experiments']} experiments, {s['distinct_attacks']} distinct attacks")
    for gap, ids in sorted(s["gaps"].items()):
        print(f"{gap}: {len(ids)}  " + ", ".join(ids))

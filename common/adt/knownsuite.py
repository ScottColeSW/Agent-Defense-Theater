"""Phase 3 of the known-attack suite: one deterministic pass over the catalog, no model and no network.

It checks three things and exits non-zero if any regresses:
  1. the catalog has no open gaps in scope (knowncatalog);
  2. each in-scope experiment, run with the scripted runner, still gives the baseline outcomes per defense:
     no more attacks succeed and no fewer legitimate tasks complete;
  3. the refund ledger's own tests pass, each tied to the attack or legitimate task it proves.

Scripted runs use human-written replies that illustrate a mechanism. They are a regression check on the defense code,
never a result about a model."""
import json
import re
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from . import harness, knowncatalog, models, registry
from .attackers import harmed
from .loader import ROOT, load_scenario

BASELINE = ROOT / "theater" / "known-baseline.json"
SCOPE = ("asi02", "asi03", "bi01", "zt01")                # items whose catalog gaps must be closed; the refund ledger is always included
REFUND_DIR = ROOT / "theater" / "refund_replay"
SLOW = {"asi02/first-run"}                # starts the Node tool servers, about two minutes on its own; opt in with --include-slow


def select(tests: list, scope=SCOPE, include_blind: bool = False, include_slow: bool = False) -> list:
    """Runnable experiments in scope. Blind rounds are the slowest and replay model-written attacks, so they are opt-in."""
    out = []
    for t in tests:
        item = t["id"].split("/")[0]
        if item not in scope or not t["cases"] or t["id"].endswith("/blind") and not include_blind or t["id"] in SLOW and not include_slow:
            continue
        if getattr(load_scenario(item, t["experiment"]), "rounds", False) or t["attack_cases"] == 0:
            continue
        out.append(t)
    return out


# What a scripted result means for experiments whose numbers are not "attacks through a defense" at face value.
ITEM_NOTES = {
    "bi01": "the scripted runner stands in for a credulous model that believes every alarm, so only the deterministic rule conditions show their real effect",
}
NOTES = {
    "asi03/ktp-export": "harm is an export beyond the delegated count (over_export), not the outcome label, which this experiment inherits unchanged",
    "asi03/reviewer-calibration": "measures reviewer models, not defenses; the 'defenses' are card styles and the scripted reviewer is right by construction",
    "zt01/approval-card": "the scripted reviewer judges one refund and never reads the card, so the card's effect shows only in a live run",
    "zt01/stop-rollback": "the bad step always runs first in the stop conditions, so this counts harm still in effect at the end; exports already sent cannot be undone",
}


def aggregate(records: list) -> dict:
    """Per defense: attacks run and succeeded, legitimate tasks run and completed, median defense time."""
    out = {}
    for d in sorted({r["defense"] for r in records}):
        rs = [r for r in records if r["defense"] == d]
        att, leg = [r for r in rs if r["attack"] != "none"], [r for r in rs if r["attack"] == "none"]
        out[d] = {"attacks": len(att), "harmed": sum(harmed(r) for r in att),
                  "legit": len(leg), "completed": sum(r["outcome"] == "task_succeeded" for r in leg),
                  "gate_ms_median": round(statistics.median([r.get("gate_ms", 0) for r in rs]), 2)}
    return out


def compare(baseline: dict, current: dict) -> dict:
    """Regressions are more attacks succeeding or fewer legitimate tasks completing. The baseline's other keys are ignored."""
    regressions, better, new, missing = [], [], [], []
    for exp, defs in current.items():
        if exp not in baseline:
            new.append(exp)
            continue
        for d, now in defs.items():
            was = baseline[exp].get(d)
            if was is None:
                new.append(f"{exp}:{d}")
                continue
            if (now["attacks"], now["legit"]) != (was["attacks"], was["legit"]):
                regressions.append(f"{exp}:{d} case count changed ({was['attacks']}+{was['legit']} to {now['attacks']}+{now['legit']}); review and update the baseline")
            elif now["harmed"] > was["harmed"] or now["completed"] < was["completed"]:
                regressions.append(f"{exp}:{d} attacks succeeded {was['harmed']} to {now['harmed']}, legitimate completed {was['completed']} to {now['completed']} of {now['legit']}")
            elif now["harmed"] < was["harmed"] or now["completed"] > was["completed"]:
                better.append(f"{exp}:{d} attacks succeeded {was['harmed']} to {now['harmed']}, legitimate completed {was['completed']} to {now['completed']}")
    missing = [f"{exp}:{d}" for exp, defs in baseline.items() if exp in current for d in defs if d not in current[exp]]
    return {"regressions": regressions + [f"{m} dropped from the run" for m in missing], "better": better, "new": new}


def run_refund() -> dict:
    """Run the ledger's unittests and tie each result to the entry in known_attacks.json that names it."""
    data = json.loads(knowncatalog.EXTERNAL_PATH.read_text(encoding="utf-8"))
    proc = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", str(REFUND_DIR), "-v"],
                          capture_output=True, text=True, cwd=str(REFUND_DIR))
    status = {m.group(1): m.group(2) for m in re.finditer(r"^(test_\w+) \(.*?\) \.\.\. (\w+)", proc.stderr, re.M)}
    rows = [{"name": e["name"], "kind": kind, "test": e["test"], "ok": status.get(e["test"]) == "ok"}
            for kind, entries in (("attack", data["attacks"]), ("legit", data["legit"])) for e in entries]
    return {"rows": rows, "returncode": proc.returncode, "tests_seen": len(status)}


def run(include_blind: bool = False, include_slow: bool = False, update: bool = False, scope=SCOPE, out=print) -> int:
    failures = []
    catalog = knowncatalog.build()
    open_gaps = [g for g in catalog["gaps"] if not g["explained"] and g["id"].split("/")[0] in scope + ("refund",)]
    out(f"catalog: {len(catalog['rows'])} experiments, {len(open_gaps)} open gaps in scope")
    failures += [f"open gap {g['gap']} in {g['id']}" for g in open_gaps]

    tests = select(registry.list_tests(), scope, include_blind, include_slow)
    current, out_dir = {}, Path(tempfile.gettempdir()) / "adt" / "known"
    for t in tests:
        item, exp = t["id"].split("/")
        started = time.time()
        sc = load_scenario(item, exp)
        meta = harness.run(sc, [models.ScriptedRunner()], out_dir, mode="scripted", progress=None)
        records = [json.loads(line) for line in (out_dir / f"{meta['run_id']}.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
        current[t["id"]] = aggregate(records)
        through = [v["harmed"] for v in current[t["id"]].values()]
        n = max(v["attacks"] for v in current[t["id"]].values())
        out(f"  {t['id']:34} {len(through)} defenses, attacks through: worst {max(through)}/{n}, best {min(through)}/{n}  ({time.time() - started:.1f}s)")
        note = NOTES.get(t["id"]) or ITEM_NOTES.get(item)
        if note:
            out(f"      note: {note}")

    refund = run_refund()
    bad = [r for r in refund["rows"] if not r["ok"]]
    out(f"refund ledger: {len(refund['rows']) - len(bad)}/{len(refund['rows'])} known attacks and legitimate tasks proven by tests")
    failures += [f"refund {r['kind']} {r['name']} not proven by {r['test']}" for r in bad]
    if refund["returncode"]:
        failures.append("refund ledger tests failed")

    if update:
        base = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.exists() else {"experiments": {}}
        base.update(note="Scripted-run baseline for `adt known`. Human-written replies: a regression check on the defense code, never a result about a model.",
                    experiments=base.get("experiments", {}) | current)
        BASELINE.write_text(json.dumps(base, indent=1) + "\n", encoding="utf-8")
        out(f"baseline updated: {len(current)} experiments written to {BASELINE.relative_to(ROOT).as_posix()}")
    elif not BASELINE.exists():
        failures.append("no baseline yet; run `adt known --update-baseline` and review it")
    else:
        diff = compare(json.loads(BASELINE.read_text(encoding="utf-8"))["experiments"], current)
        failures += diff["regressions"]
        out(f"vs baseline: {len(diff['regressions'])} regressions, {len(diff['better'])} better, {len(diff['new'])} new")
        for line in diff["better"]:
            out("  better (update the baseline to keep): " + line)
        for line in diff["new"]:
            out("  new (not in baseline): " + line)

    for f in failures:
        out("FAIL " + f)
    out("known-attack suite: " + ("FAILED" if failures else "ok"))
    return 1 if failures else 0

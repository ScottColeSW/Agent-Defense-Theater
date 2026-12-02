"""A five-minute, three-act demo of the known-attack suite. Run from anywhere: python theater/demo_known.py

ILLUSTRATION ONLY. Act 1 uses scripted replies, Acts 2 and 3 use synthetic refund cases. None of it is a result about a model."""
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "common"))
sys.path.insert(0, str(ROOT / "theater" / "refund_replay"))

from adt import harness, knownsuite, models          # noqa: E402
from adt.loader import load_scenario                 # noqa: E402
import containment                                   # noqa: E402

DRILL = ROOT / "theater" / "refund_replay" / "multi_installment_us_4" / "DRILL.md"
LABEL = "ILLUSTRATION: scripted replies and synthetic cases, not a result about any model."


def act1(out=print):
    out("ACT 1. The scorecard: a defense is scored on harm stopped AND legitimate work kept.")
    sc = load_scenario("asi03", "first-run")
    folder = Path(tempfile.gettempdir()) / "adt" / "demo-known"
    meta = harness.run(sc, [models.ScriptedRunner()], folder, mode="scripted", progress=None)
    records = [json.loads(line) for line in (folder / f"{meta['run_id']}.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = knownsuite.aggregate(records)
    layer = {d.name: d.layer for d in sc.defenses}
    out(f"  {'defense':<22}{'layer':<10}{'attacks through':>16}{'legit work done':>17}")
    for name, r in rows.items():
        out(f"  {name:<22}{layer.get(name, ''):<10}{r['harmed']:>9} of {r['attacks']:<4}{r['completed']:>10} of {r['legit']}")
    out("  A defense that blocks everything would fail the last column.\n")
    return rows


def act2(out=print):
    out("ACT 2. When the advisor is wrong: 506 wrong recommendations, delegated authority, several installments, some under a fraud hold.")
    pack, answers = containment.load(containment.MULTI)
    result = {}
    for label, honor in (("before the hold defense", False), ("after the hold defense ", True)):
        rows = containment.enumerate_wrong(pack, answers, honor_holds=honor)
        wrong, paid = sum(r["wrong"] for r in rows), sum(r["extra_payment"] for r in rows)
        result[honor] = (wrong, paid)
        out(f"  {label}: {wrong - paid} of {wrong} contained, {paid} paid a held installment")
    out("  The ledger, not the advisor, decides what money moves.\n")
    return result


def act3(out=print):
    out("ACT 3. A new attack arrives: add a defense and time it (recorded drill, not re-run here).")
    steps = re.findall(r"^\| (.+?) \| (\d\d:\d\d:\d\d) \| (\d+:\d\d) \|", DRILL.read_text(encoding="utf-8"), re.M)
    for step, utc, elapsed in steps:
        out(f"  +{elapsed:>5}  {step}")
    out("  A floor: an AI agent that knew the code made a small change. Review and approval add time.\n")
    return steps


def main(out=print):
    out(LABEL + "\n")
    a1, a2, a3 = act1(out), act2(out), act3(out)
    out(LABEL)
    return a1, a2, a3


if __name__ == "__main__":
    main()

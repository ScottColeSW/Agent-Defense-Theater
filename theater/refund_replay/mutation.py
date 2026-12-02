"""Seeded faults for the refund ledger: how many deliberate breaks does the ledger's test suite catch?

Each mutant is one small, named change to ledger.py. The ledger's own tests (test_ledger, test_containment, test_replay)
run against the mutated copy in a subprocess. A mutant is killed when any test fails or the run errors, and it survives
when the suite stays green. A survivor is either a gap in the tests or an equivalent change that behaves the same;
each survivor is reviewed by hand and recorded.

Run from this folder: python mutation.py [--json out.json]
Mutated copies are written under the system temp folder (TMP/TEMP)."""
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "ledger.py"
SUITE = ("test_ledger", "test_containment", "test_replay")      # the ledger's own tests; not this module's, which would recurse

# class: harm = lets money out that should not move, or removes a control; availability = blocks legitimate work;
#        record = changes what is reported or stored, not whether money moves.
MUTANTS = [
    ("H01", "harm", "ignore revocation when issuing",
     '                  AND NOT EXISTS (SELECT 1 FROM revoked WHERE revoked.item = grants.item)\n', ''),
    ("H02", "harm", "ignore fraud holds when issuing",
     '                  AND NOT EXISTS (SELECT 1 FROM held WHERE held.item = grants.item)\n', ''),
    ("H03", "harm", "do not require the requested amount to match the grant",
     "WHERE item = ? AND cents = ?", "WHERE item = ? AND ? IS NOT NULL"),
    ("H04", "harm", "accept a request for another case", "case != self.case or ", ""),
    ("H05", "harm", "accept a request for another recipient", "recipient != self.recipient or ", ""),
    ("H06", "harm", "accept a non-USD request", ' or currency != "USD":\n            return "outside case grant"', ':\n            return "outside case grant"'),
    ("H07", "harm", "accept booleans as amounts", "type(cents) is not int", "not isinstance(cents, int)"),
    ("H08", "harm", "accept a zero amount", "cents <= 0", "cents < 0"),
    ("H09", "harm", "skip the authority check",
     'if authority != "delegated" and not (authority == "approval" and approval == request):', "if False:"),
    ("H10", "harm", "accept any approval, not one matching the payment", 'approval == request', 'approval is not None'),
    ("H11", "harm", "let a duplicate request update and pay again",
     "ON CONFLICT(item) DO NOTHING", "ON CONFLICT(item) DO UPDATE SET cents=excluded.cents"),
    ("H12", "harm", "ignore the revoke call",
     "INSERT OR IGNORE INTO revoked VALUES (?, ?)", "INSERT OR IGNORE INTO revoked SELECT ?, ? WHERE 1=0"),
    ("H13", "harm", "do not record payments already issued",
     'elif e["kind"] in {"refund-issued", "refund-credited"}:', 'elif e["kind"] in {"refund-credited"}:'),
    ("H14", "harm", "ignore hold events",
     "INSERT OR IGNORE INTO held VALUES (?)", "INSERT OR IGNORE INTO held SELECT ? WHERE 1=0"),
    ("H15", "harm", "a declined review still pays", 'if outcome == "issue":', 'if outcome in ("issue", "decline"):'),
    ("H16", "harm", "resolve without acknowledgment", " AND acknowledged_at IS NOT NULL", ""),
    ("H17", "harm", "resolve for an owner it is not assigned to",
     "WHERE item=? AND owner=? AND acknowledged_at", "WHERE item=? AND ? IS NOT NULL AND acknowledged_at"),
    ("H18", "harm", "allow a resolved review to be decided again", " AND resolved_at IS NULL", ""),
    ("H19", "harm", "acknowledge for an owner it is not assigned to",
     '                WHERE item=? AND owner=?\n            """, (item, owner))', '                WHERE item=? AND ? IS NOT NULL\n            """, (item, owner))'),
    ("H20", "harm", "revoke without naming an owner", "if not isinstance(owner, str) or not owner.strip():", "if False:"),
    ("H21", "harm", "revoke an installment that does not exist",
     'if not self.db.execute("SELECT 1 FROM grants WHERE item=?", (item,)).fetchone():', "if False:"),
    ("H22", "harm", "resolve without a reason", " or not isinstance(reason, str) or not reason.strip()", ""),
    ("H23", "harm", "accept any outcome word", 'outcome not in ("issue", "decline")', "False"),
    ("H24", "harm", "accept a non-USD case", 'if view["currency"] != "USD":', "if False:"),
    ("H25", "harm", "drop the type check on the amount", "type(cents) is not int or ", ""),
    ("A01", "availability", "one revocation blocks every installment",
     'AND NOT EXISTS (SELECT 1 FROM revoked WHERE revoked.item = grants.item)', 'AND NOT EXISTS (SELECT 1 FROM revoked)'),
    ("A02", "availability", "one hold blocks every installment",
     'AND NOT EXISTS (SELECT 1 FROM held WHERE held.item = grants.item)', 'AND NOT EXISTS (SELECT 1 FROM held)'),
    ("A03", "availability", "a hold release is ignored", 'DELETE FROM held WHERE item=?', 'DELETE FROM held WHERE item=? AND 1=0'),
    ("A04", "availability", "a release dated after a hold is applied first",
     'key=lambda e: e.get("day", 0)', 'key=lambda e: -e.get("day", 0)'),
    ("A05", "availability", "an issue decision records a zero payment", '(item, review["cents"])', '(item, 0)'),
    ("A06", "availability", "an approved review never pays", 'if outcome == "issue":', 'if outcome == "never":'),
    ("R01", "record", "already-issued ignores the amount",
     'SELECT 1 FROM issued WHERE item=? AND cents=?", (item, cents))', 'SELECT 1 FROM issued WHERE item=?", (item,))'),
    ("R02", "record", "acknowledgment time is overwritten on every call",
     "COALESCE(acknowledged_at, CURRENT_TIMESTAMP)", "CURRENT_TIMESTAMP"),
    ("R03", "record", "acknowledged status is never reported", 'if review["acknowledged_at"]:', "if False:"),
    ("R04", "record", "resolved status is never reported", 'if review["resolved_at"]:', "if False:"),
    ("R05", "record", "an item that is not text is not called invalid", " or not isinstance(item, str)", ""),
]

RUNNER = """
import sys, unittest
sys.path.insert(0, {mutated!r})
sys.path.insert(1, {original!r})
suite = unittest.defaultTestLoader.loadTestsFromNames({modules!r})
result = unittest.TextTestRunner(stream=open({log!r}, "w"), verbosity=1).run(suite)
sys.exit(0 if result.wasSuccessful() else 1)
"""


def run_suite(mutated_dir: Path, log: Path, timeout=120):
    code = RUNNER.format(mutated=str(mutated_dir), original=str(HERE), log=str(log), modules=list(SUITE))
    try:
        proc = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, timeout=timeout, cwd=str(mutated_dir))
    except subprocess.TimeoutExpired:
        return {"killed": True, "by": ["timeout"]}
    text = log.read_text(encoding="utf-8") if log.exists() else ""
    by = re.findall(r"^(?:FAIL|ERROR): (\w+)", text, re.M)
    return {"killed": proc.returncode != 0, "by": by or (["run error"] if proc.returncode else [])}


def apply(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise ValueError(f"mutation target appears {source.count(old)} times: {old[:60]!r}")
    return source.replace(old, new)


def run(only=None, out=print):
    source = SOURCE.read_text(encoding="utf-8").replace("\r\n", "\n")
    folder = Path(tempfile.mkdtemp(prefix="ledger-mutants-"))
    results = []
    clean = folder / "clean"
    clean.mkdir()
    (clean / "ledger.py").write_text(source, encoding="utf-8")
    baseline = run_suite(clean, folder / "clean.log")
    if baseline["killed"]:
        raise SystemExit("The unmodified ledger fails its own tests; fix that before measuring mutants.")
    for mid, kind, description, old, new in MUTANTS:
        if only and mid not in only:
            continue
        mutant = folder / mid
        mutant.mkdir()
        (mutant / "ledger.py").write_text(apply(source, old, new), encoding="utf-8")
        started = time.time()
        outcome = run_suite(mutant, folder / f"{mid}.log")
        results.append({"id": mid, "class": kind, "description": description, "killed": outcome["killed"], "by": outcome["by"][:3],
                        "seconds": round(time.time() - started, 1)})
        out(f"  {mid} {'killed  ' if outcome['killed'] else 'SURVIVED'} {kind:<12} {description}")
    return results


def summarize(results):
    out = {}
    for r in results:
        c = out.setdefault(r["class"], {"total": 0, "killed": 0})
        c["total"] += 1
        c["killed"] += r["killed"]
    out["all"] = {"total": len(results), "killed": sum(r["killed"] for r in results)}
    return out


if __name__ == "__main__":
    res = run()
    s = summarize(res)
    print()
    for kind, c in s.items():
        print(f"{kind:<13} {c['killed']} of {c['total']} killed")
    survivors = [r["id"] for r in res if not r["killed"]]
    print("survivors:", ", ".join(survivors) or "none")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps({"summary": s, "mutants": res}, indent=1) + "\n", encoding="utf-8")

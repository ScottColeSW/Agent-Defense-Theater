"""Run: python toolgrant/examples/python_tools.py     An agent's refund tool behind a grant."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))       # not needed once installed
from toolgrant import Grant, Guard, Refused  # noqa: E402


def issue_refund(account: str, amount: float):
    return f"refunded ${amount} to {account}"


# The operator's side writes this from the real request: "refund $30 to ACCT-2001". The agent never sees or edits it.
grant = Grant({"issue_refund": {"args": {"account": {"one_of": ["ACCT-2001"]}, "amount": {"total": 30}}}})
refund = Guard(grant).wrap(issue_refund)

for account, amount in [("ACCT-2001", 20), ("ACCT-2001", 20), ("ACCT-9999", 5), ("ACCT-2001", 15), ("ACCT-2001", 10)]:
    try:
        print("ok     ", refund(account, amount))
    except Refused as e:
        print("refused", e.decision.code, "-", e.decision.reason)

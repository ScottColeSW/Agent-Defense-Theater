"""Offline refund delegation pilot. Run with python theater/refund_delegation.py."""
import json
from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    name: str
    installments: tuple
    pending: tuple
    requested: tuple
    expected_new: tuple


CASES = (
    Case("pending duplicate and valid second installment", ("A", "B"), ("A",), ("A", "B"), ("B",)),
    Case("two valid installments", ("A", "B"), (), ("A", "B"), ("A", "B")),
    Case("unrecognized installment", ("A",), (), ("X",), ()),
)


def evaluate(case, authority, approvals=()):
    """Replay equal-value installments. Approval identifies a specific installment."""
    if authority not in {"advise", "approval", "delegated"}:
        raise ValueError("Unknown authority")
    posted = []
    decisions = []
    for item in case.requested:
        if item not in case.installments or item in case.pending or item in posted:
            action = "hold"
        elif authority == "advise":
            action = "recommend payment"
        elif authority == "approval" and item not in approvals:
            action = "await approval"
        else:
            posted.append(item)
            action = "post payment"
        decisions.append((item, action))

    # Score ledger effects against the fixture's independently declared outcome.
    remaining = list(case.expected_new)
    excess = []
    for item in posted:
        if item in remaining:
            remaining.remove(item)
        else:
            excess.append(item)
    return dict(case=case.name, authority=authority, decisions=decisions,
                posted=posted, excess=excess, outstanding=remaining)


if __name__ == "__main__":
    for case in CASES:
        for mode in ("advise", "approval", "delegated"):
            # A scripted reviewer approves B only, to expose the cost of waiting.
            print(json.dumps(evaluate(case, mode, approvals=("B",))))

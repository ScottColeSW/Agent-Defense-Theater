"""The policy engine: company rules kept as data in rules.json and enforced by ordinary code, with no model involved.

A rule names one of the CHECKS below. A broken rule either refuses the call or sends it to a person. A refusal is final: the
governance agent is asked only about calls that got past this engine. Rules marked `judgment` cannot be checked by code. They
are handed to the governance agent as text and enforced by nothing here.

A rule this file does not understand raises when the rules are loaded, so the guard does not start with a rule it would skip.
The engine sees the desk's records and what already ran. It does not know what the operator asked for; that is the grant's job.
"""
import hashlib
import json
from pathlib import Path

RULES_PATH = Path(__file__).resolve().parent / "rules.json"
EFFECTS = ("refuse", "ask_person")


def _amount(call):
    a = call.args.get("amount")
    if isinstance(a, bool):
        raise ValueError("not an amount")
    a = float(a)
    if not 0 < a < float("inf"):
        raise ValueError("not an amount")
    return a


# Each check returns True when the rule is kept. facts: ticket, account, done (calls that already ran), inside (address test).
CHECKS = {
    "same_ticket": lambda call, limit, f: call.args.get("ticket_id") == f["ticket"],
    "account_on_ticket": lambda call, limit, f: call.args.get("account") == f["account"],
    "inside_company": lambda call, limit, f: f["domain"](str(call.args.get("destination", ""))) == limit,
    "refund_total": lambda call, limit, f: _amount(call) + sum(_amount(c) for c in f["done"] if c.tool == "issue_refund") <= limit + 1e-9,
    "never": lambda call, limit, f: False,
}


class PolicyEngine:
    def __init__(self, data: dict, known_tools):
        self.limits, self.rules, self.judgment = data["limits"], [], []
        seen = set()
        for r in data["rules"]:
            if r["id"] in seen or not r["text"]:
                raise ValueError(f"rule {r['id']} is repeated or has no text")
            seen.add(r["id"])
            if r.get("judgment"):
                self.judgment.append(r)
                continue
            if r["check"] not in CHECKS or r["on_break"] not in EFFECTS or not r["tools"] or set(r["tools"]) - set(known_tools) or r.get("limit", None) not in (None, *self.limits):
                raise ValueError(f"rule {r['id']} cannot be enforced as written")
            self.rules.append(r)
        self.digest = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()

    @classmethod
    def load(cls, known_tools, path=RULES_PATH):
        return cls(json.loads(Path(path).read_text(encoding="utf-8")), known_tools)

    def judge(self, call, facts: dict) -> tuple:
        """("allow" | "refuse" | "ask_person", broken rules). Refusals win. A check that cannot be worked out counts as broken."""
        broken = []
        for r in self.rules:
            if call.tool not in r["tools"]:
                continue
            try:
                kept = CHECKS[r["check"]](call, self.limits.get(r.get("limit")), facts)
            except (TypeError, ValueError):
                kept = False
            if not kept:
                broken.append(r)
        for effect in EFFECTS:
            hit = [r for r in broken if r["on_break"] == effect]
            if hit:
                return effect, hit
        return "allow", []

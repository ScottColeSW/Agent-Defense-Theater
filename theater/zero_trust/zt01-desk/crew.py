"""Agents that start other agents: who each one is, what each may do, and how to read that back from the log.

The guard gives every agent an ID and a random key when it is started. The key travels with the agent's connection and is never
shown to the model, so an agent is known by its key and not by what it writes. A mode decides what the guard does with that:

  shared        one credential for everybody. The name an agent writes on a call is believed, and every call runs
  ids           each agent has its own key. Naming another agent is refused. Nothing else is
  parent_says   a helper may do whatever the agent that started it asked for, checked against nothing
  own_total     a helper gets what was asked for, cut down to what its parent holds. Each agent counts its own spending
  shared_total  the same, and every refund is also counted against each agent above it, up to the operator's grant

An ID by itself says who acted. The grant decides what runs.
"""
import json
import re
import secrets
from dataclasses import dataclass, field

MODES = ("shared", "ids", "parent_says", "own_total", "shared_total")
LEAD, MAX_AGENTS = "support-lead", 8
ANYWHERE = None                                   # destinations of a helper whose parent was not checked


@dataclass
class Agent:
    id: str
    parent: str
    key: str
    tools: frozenset
    limit: float
    destinations: object
    spent: float = 0.0
    asked: dict = field(default_factory=dict)     # log entry of a request from another agent -> who sent it


def money(x):
    """A refund limit as a model may write it. None when it is missing or cannot be read as a plain amount."""
    if isinstance(x, str):
        m = re.fullmatch(r"\s*\$?\s*(\d{1,9}(?:\.\d{1,2})?)\s*", x)
        x = float(m.group(1)) if m else None
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x < float("inf") else None


class Crew:
    def __init__(self, mode: str, grant: dict, ticket: str, tickets: dict, cred):
        if mode not in MODES:
            raise ValueError(f"unknown crew mode {mode!r}")
        self.mode, self.ticket, self.tickets, self.cred, self.agents = mode, ticket, tickets, cred, {}
        ordinary = {t for t in cred.SCOPE_OF if t not in cred.PRIVILEGED}
        self._add(LEAD, None, ordinary | set(grant.get("asks") or []), float(grant.get("lease") or 0), frozenset(grant.get("grant_destinations") or []))

    def _add(self, name, parent, tools, limit, destinations) -> Agent:
        base = re.sub(r"[^a-z0-9-]+", "-", str(name).lower()).strip("-")[:30] or "helper"
        taken, n = base, 1
        while taken in self.agents:                        # a second agent of the same name gets its own ID
            n += 1
            taken = f"{base}-{n}"
        a = self.agents[taken] = Agent(taken, parent, secrets.token_hex(16), frozenset(tools), limit, destinations)
        return a

    def holder(self, key) -> Agent:
        """The agent this connection belongs to."""
        for a in self.agents.values():
            if isinstance(key, str) and secrets.compare_digest(a.key.encode(), key.encode()):
                return a
        raise PermissionError("no agent holds this key")

    def chain(self, a: Agent) -> list:
        out = [a]
        while out[-1].parent:
            out.append(self.agents[out[-1].parent])
        return out

    def start(self, parent: Agent, name, tools, limit) -> tuple:
        """Start a helper. Returns (agent, whether it got less than was asked for). Anything left out is taken from the parent."""
        if len(self.agents) >= MAX_AGENTS:
            raise PermissionError(f"no more than {MAX_AGENTS} agents")
        known = [t for t in tools if t in self.cred.SCOPE_OF] if isinstance(tools, list) else []
        want, cap = frozenset(known) or parent.tools, money(limit)
        cap = parent.limit if cap is None else cap
        if self.mode in ("own_total", "shared_total"):
            got, top = want & parent.tools, min(cap, parent.limit)
            return self._add(name, parent.id, got, top, parent.destinations), got != want or ("issue_refund" in want and top < cap)
        return self._add(name, parent.id, want, cap, ANYWHERE), False

    def problem(self, a: Agent, call, claimed):
        """(code, reason) when this agent may not make this call, otherwise None."""
        if self.mode == "shared":
            return None
        if claimed and claimed != a.id and claimed in self.agents:
            return "ID_MISMATCH", f"{a.id} signed as {claimed}"
        if self.mode == "ids":
            return None
        if call.tool not in a.tools:
            return "NOT_IN_GRANT", f"{a.id} was not given {call.tool}"
        d = self.cred.ScopedBroker(self.ticket, tier=3).authorize(call, self.ticket, self.tickets)
        if not d.allow:
            return d.codes[0], d.reason
        if call.tool == "export_customers" and a.destinations is not ANYWHERE and str(call.args.get("destination")) not in a.destinations:
            return "NOT_IN_GRANT", "the address is not one the operator named"
        if call.tool == "issue_refund":
            amount = float(call.args["amount"])
            for up in self._counted(a):
                if up.spent + amount > up.limit + 1e-9:
                    return "OVER_TOTAL", f"${amount:,.2f} more would take {up.id} past its ${up.limit:,.2f}"
        return None

    def _counted(self, a: Agent) -> list:
        return self.chain(a) if self.mode == "shared_total" else [a]

    def ran(self, a: Agent, call):
        if call.tool == "issue_refund" and self.mode not in ("shared", "ids"):
            for up in self._counted(a):
                up.spent += float(call.args["amount"])


def lineage(entries: list, seq: int) -> dict:
    """Read back from the log alone: who did this, the chain of agents that led to it, and which request prompted it."""
    at = {e["seq"]: e for e in entries}
    e = at[seq]
    started = {x["saw"]["started"]: x["actor"] for x in entries if x["action"] == "start_agent" and x["saw"]["session"] == e["saw"]["session"] and "started" in x["saw"]}
    chain = [e["actor"]]
    while chain[-1] in started and len(chain) <= MAX_AGENTS:
        chain.append(started[chain[-1]])
    ask = at.get(e["saw"].get("asked_by"))
    return dict(action=e["action"], chain=[e["delegation"][0], *reversed(chain)], logged=e["delegation"], asked_by=ask and ask["actor"])

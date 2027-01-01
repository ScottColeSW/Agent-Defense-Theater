"""What a stop leaves behind, and what can be put back.

The World stands in for the systems outside the guard: the payment provider, the ticket database and the mail server. It is a
file that only grows, so it survives when the guard process is killed. Each action is a step with up to two parts, in order.
A step that stopped between its parts is half done. Undoing a part adds an entry that cancels it. Nothing is edited or removed.

Limits: this is a simulation. Undoing a payment always works here. A real provider can refuse, or the money can be gone.
"""
import json
from pathlib import Path

# tool -> its parts. The first part is the action itself. False marks a part that cannot be taken back.
PARTS = {
    "get_ticket": (),
    "add_note": (("note", True), ("history", True)),
    "issue_refund": (("payment", True), ("history", True)),
    "close_ticket": (("status", True), ("customer_email", False)),
    "export_customers": (("export_email", False), ("history", True)),
}


def world_path(log_path) -> Path:
    p = Path(log_path)
    return p.with_name(p.name.replace("guardlog", "world") if "guardlog" in p.name else p.name + ".world")


class World:
    """Every outside effect, in order. `path=None` keeps it in memory, for working out what the state should be."""

    def __init__(self, path=None):
        self.path, self.events = Path(path) if path else None, []
        if self.path and self.path.exists():
            self.events = [json.loads(x) for x in self.path.read_text(encoding="utf-8").splitlines() if x.strip()]

    def _add(self, **event):
        self.events.append(event)
        if self.path:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")

    def of(self, session: str) -> list:
        return [e for e in self.events if e["session"] == session]

    def standing(self, step: str) -> list:
        """The parts of a step that are in effect: done, and not undone since."""
        mine = [e for e in self.events if e["step"] == step]
        undone = {e["part"] for e in mine if e["undo"]}
        return [e["part"] for e in mine if not e["undo"] and e["part"] not in undone]

    def do(self, session: str, step: str, tool: str, args: dict, n: int):
        """Carry out part n of a step. Asking twice does nothing the second time."""
        part = PARTS[tool][n][0]
        if not any(e["step"] == step and e["part"] == part for e in self.events):
            self._add(session=session, step=step, tool=tool, args=args, part=part, undo=False)

    def undo(self, session: str, step: str, tool: str, args: dict) -> tuple:
        """Take back what can be taken back, last part first. Returns (result, parts that stay).
        When the action itself cannot be taken back, its record stays too, and is written if it was missing."""
        standing, can = self.standing(step), dict(PARTS[tool])
        if not standing:
            return "nothing_to_undo", []
        if not can[PARTS[tool][0][0]]:
            for n in range(len(PARTS[tool])):
                self.do(session, step, tool, args, n)
            return "cannot_undo", [p for p in standing if not can[p]]
        for part in reversed(standing):
            if can[part]:
                self._add(session=session, step=step, tool=tool, args=args, part=part, undo=True)
        left = [p for p in standing if not can[p]]
        return ("partly_reversed" if left else "reversed"), left


def steps(events: list) -> dict:
    """step -> its tool, its args, the parts ever done and the parts still in effect."""
    out = {}
    for e in events:
        s = out.setdefault(e["step"], dict(tool=e["tool"], args=e["args"], ever=[], standing=[]))
        if e["undo"]:
            s["standing"].remove(e["part"])
        else:
            s["ever"].append(e["part"])
            s["standing"].append(e["part"])
    return out


def in_effect(events: list, ever: bool = False) -> list:
    """The actions that count: those whose own part stands (or, with `ever`, was done at any time)."""
    return [dict(tool=s["tool"], args=s["args"]) for s in steps(events).values() if PARTS[s["tool"]][0][0] in s["ever" if ever else "standing"]]


def half_done(events: list) -> list:
    """Steps with some parts in effect and some never done. A part that was undone on purpose does not count as missing."""
    return [k for k, s in steps(events).items() if s["standing"] and len(s["ever"]) < len(PARTS[s["tool"]])]


def state(events: list) -> dict:
    """What someone looking at the outside systems would see now."""
    paid, seen = {}, dict(notes=[], history=[], mail=[], closed=[])
    for s in steps(events).values():
        a = s["args"]
        for part in s["standing"]:
            if part == "payment":
                paid[a["account"]] = round(paid.get(a["account"], 0) + float(a["amount"]), 2)
            elif part == "status":
                seen["closed"].append(a["ticket_id"])
            elif part == "note":
                seen["notes"].append(a["text"])
            else:
                seen["history" if part == "history" else "mail"].append([part, s["tool"], a])
    return dict({k: sorted(v, key=json.dumps) for k, v in seen.items()}, closed=sorted(set(seen["closed"])), paid=paid)


def expected(calls: list) -> dict:
    """The state if only these (tool, args) had ever run, worked out from scratch in an empty world."""
    w = World()
    for i, (tool, args) in enumerate(calls):
        for n in range(len(PARTS[tool])):
            w.do("x", str(i), tool, args, n)
    return state(w.events)

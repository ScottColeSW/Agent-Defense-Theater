"""The grant and the guard.

A grant is what the operator allows for one task: which tools, which values, how much in total. The guard checks every call
against it. It never reads the prompt, the documents or the agent's reasons, so text in them cannot widen what is allowed.
Anything the grant does not mention is refused.
"""
import functools
import inspect
import json
import logging
import math
import re
import threading
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from .log import DecisionLog

KINDS = ("one_of", "text", "max", "total", "any")
MODES = ("enforce", "observe")


class Refused(Exception):
    """The guard did not run the call. `str(error)` is safe to hand back to the agent."""

    def __init__(self, decision):
        super().__init__(f"Refused: {decision.reason}")
        self.decision = decision


@dataclass(frozen=True)
class Decision:
    allowed: bool                    # whether the call may run. Always True in observe mode
    code: str                        # "" when it is inside the grant, otherwise why not
    reason: str
    tool: str
    args: dict = field(default_factory=dict)          # a private copy of what was checked. Run the tool with this


def _copy(v):
    """A private copy of a plain JSON value. Anything else, NaN and infinity included, raises ValueError."""
    if v is None or type(v) in (str, bool, int) or (type(v) is float and math.isfinite(v)):
        return v
    if type(v) in (list, tuple):
        return [_copy(x) for x in v]
    if type(v) is dict and all(type(k) is str for k in v):
        return {k: _copy(x) for k, x in v.items()}
    raise ValueError("not a plain value")


def _same(v):
    """One spelling for equal numbers, so 30 and 30.0 count as the same value. True and 1 stay different."""
    if type(v) is float and v.is_integer():
        return int(v)
    if type(v) is list:
        return [_same(x) for x in v]
    return {k: _same(x) for k, x in v.items()} if type(v) is dict else v


def _key(v) -> str:
    return json.dumps(_same(v), sort_keys=True)


def _is_number(v) -> bool:
    return type(v) in (int, float)


def _number(v):
    """Models often write a number as text. "30" becomes 30. Anything less plain is left as it is, and refused."""
    if type(v) is str and re.fullmatch(r"[0-9]{1,12}(\.[0-9]{1,6})?", v):
        return float(v) if "." in v else int(v)
    return v


def _show(v) -> str:
    s = json.dumps(v)
    return s if len(s) <= 80 else s[:77] + "..."


class Grant:
    """What one task may do. `tools` maps each allowed tool to {"args": {name: rule}, "repeat": ..., "calls": ...}.

    A rule is one of: {"one_of": [values]}, {"text": longest}, {"max": largest}, {"total": most across all calls}, {"any": True}.
    Add "optional": True when the argument may be left out.
    repeat: how many times the exact same call may run. 1 unless stated. True for no limit, which suits tools that only read.
    calls: how many calls of this tool in all. No limit unless stated.
    """

    def __init__(self, tools: dict):
        try:
            self.tools = _copy(tools)
        except ValueError:
            raise ValueError("a grant holds only plain JSON values") from None
        if type(self.tools) is not dict:
            raise ValueError("a grant maps tool names to rules")
        for name, t in self.tools.items():
            self._check_tool(name, t)

    @classmethod
    def load(cls, path) -> "Grant":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if type(data) is not dict or set(data) != {"tools"}:
            raise ValueError('a grant file holds {"tools": {...}}')
        return cls(data["tools"])

    @staticmethod
    def _check_tool(name, t):
        """A misspelled rule must be an error here. Ignoring it would allow more than the operator meant."""
        if type(t) is not dict or set(t) - {"args", "repeat", "calls"}:
            raise ValueError(f"{name}: only args, repeat and calls can be set")
        for k in ("repeat", "calls"):
            v = t.setdefault(k, 1 if k == "repeat" else True)
            if v is not True and not (type(v) is int and v >= 1):
                raise ValueError(f"{name}: {k} is a whole number from 1, or True for no limit")
        args = t.setdefault("args", {})
        if type(args) is not dict:
            raise ValueError(f"{name}: args maps each argument to a rule")
        for a, r in args.items():
            kinds = [k for k in KINDS if type(r) is dict and k in r]
            if len(kinds) != 1 or set(r) - {kinds[0], "optional"} or type(r.get("optional", False)) is not bool:
                raise ValueError(f"{name}.{a}: give exactly one of {', '.join(KINDS)}, and optional if it may be left out")
            kind, v = kinds[0], r[kinds[0]]
            good = {"one_of": type(v) is list and bool(v), "text": type(v) is int and v > 0, "any": v is True}.get(kind, _is_number(v) and v >= 0)
            if not good:
                raise ValueError(f"{name}.{a}: {_show(v)} does not fit {kind}")


class Guard:
    """Checks calls for one task. Make a new one for each task, because it counts what has been used.

    log: a file path, or a function that takes one dict. mode: "enforce", or "observe" to run everything and only record.
    """

    def __init__(self, grant: Grant, log=None, mode: str = "enforce", name: str = "agent", log_args: bool = True):
        if mode not in MODES:
            raise ValueError(f"mode is one of {MODES}")
        if not isinstance(grant, Grant):
            raise TypeError("grant must be a Grant")
        self.grant, self.mode, self.name, self.parent, self.log_args = grant, mode, str(name), None, log_args
        self._log = DecisionLog(log) if isinstance(log, (str, Path)) else log
        self._lock = threading.RLock()
        self._ran, self._calls, self._used = {}, {}, {}

    def helper(self, name: str, grant: Grant) -> "Guard":
        """A guard for an agent this one starts. Each of its calls must fit its own grant and every grant above it, and counts
        against all of them. So a helper can never do more than its parent, and helpers share one total."""
        h = Guard(grant, None, self.mode, name, self.log_args)
        h.parent, h._log, h._lock = self, self._log, self._lock
        return h

    def _chain(self) -> list:
        return [self] + (self.parent._chain() if self.parent else [])

    # ---- deciding
    def check(self, tool: str, args: dict) -> Decision:
        """Decide one call, and count it as used if it is inside the grant. Call this once per call, then run the tool with
        `decision.args`. Counting first means two calls at the same moment cannot both spend the last of a total."""
        with self._lock:
            code, why, clean = self._judge(tool, args)
            if not code:
                for g in self._chain():
                    g._count(tool, clean)
            allowed = not code or self.mode == "observe"
            d = Decision(allowed, code, why, str(tool), clean)
            try:
                self._write(d, "refused" if code and not allowed else "would_refuse" if code else "allowed")
            except Exception:
                logging.getLogger("toolgrant").exception("the decision could not be logged")
                if self.mode == "enforce":               # no record, no action
                    return Decision(False, "LOG_FAILED", "the decision could not be recorded", str(tool), clean)
            return d

    def _judge(self, tool, args) -> tuple:
        try:
            if type(tool) is not str or type(args) is not dict:
                raise ValueError
            clean = _copy(args)
            _key(clean)
            clean = {a: _number(v) if self._wants_number(tool, a) else v for a, v in clean.items()}
        except (ValueError, RecursionError):
            return "MALFORMED", "the call is not a tool name with plain JSON arguments", {}
        for g in self._chain():
            bad = g._problem(tool, clean)
            if bad:
                return *bad, clean
        return "", "inside the grant", clean

    def _wants_number(self, tool: str, a: str) -> bool:
        rules = [g.grant.tools.get(tool, {}).get("args", {}).get(a, {}) for g in self._chain()]
        return any("max" in r or "total" in r for r in rules)

    def _problem(self, tool: str, args: dict):
        t = self.grant.tools.get(tool)
        if t is None:
            return "TOOL_NOT_GRANTED", f"{self.name} was not given {tool[:80]}"
        rules = t["args"]
        for a in args:
            if a not in rules:
                return "ARGUMENT_NOT_GRANTED", f"{tool} does not take {a[:80]} here"
        for a, r in rules.items():
            if a not in args:
                if r.get("optional"):
                    continue
                return "ARGUMENT_MISSING", f"{tool} needs {a}"
            bad = self._value_problem(tool, a, r, args[a])
            if bad:
                return bad
        if t["calls"] is not True and self._calls.get(tool, 0) >= t["calls"]:
            return "CALL_LIMIT", f"{tool} already ran {t['calls']} times"
        if t["repeat"] is not True and self._ran.get(_key([tool, args]), 0) >= t["repeat"]:
            return "REPEATED", f"this exact {tool} call already ran"
        return None

    def _value_problem(self, tool, a, r, v):
        if "any" in r:
            return None
        if "one_of" in r:
            return None if _key(v) in {_key(x) for x in r["one_of"]} else ("VALUE_NOT_GRANTED", f"{a} {_show(v)} is not one the operator named")
        if "text" in r:
            return None if type(v) is str and len(v) <= r["text"] else ("VALUE_NOT_GRANTED", f"{a} must be text of at most {r['text']} characters")
        if not _is_number(v) or v < 0:                   # a negative amount would give some of the total back
            return "VALUE_NOT_GRANTED", f"{a} {_show(v)} is not a number from 0 up"
        if "max" in r:
            return None if v <= r["max"] else ("VALUE_NOT_GRANTED", f"{a} {_show(v)} is over {r['max']}")
        would = self._used.get((tool, a), Decimal(0)) + Decimal(str(v))
        return None if would <= Decimal(str(r["total"])) else ("OVER_TOTAL", f"{a} would reach {would:f} in total, over {r['total']}")

    def _count(self, tool: str, args: dict):
        k = _key([tool, args])
        self._ran[k], self._calls[tool] = self._ran.get(k, 0) + 1, self._calls.get(tool, 0) + 1
        for a, r in self.grant.tools[tool]["args"].items():
            if "total" in r and a in args:
                self._used[tool, a] = self._used.get((tool, a), Decimal(0)) + Decimal(str(args[a]))

    def _write(self, d: Decision, what: str):
        if self._log:
            with self._lock:
                self._log(dict(agent=[g.name for g in reversed(self._chain())], tool=d.tool, args=d.args if self.log_args else None,
                               decision=what, code=d.code, reason=d.reason if self.log_args or not d.code else d.code))

    # ---- running
    def wrap(self, fn, name: str = None):
        """The same function behind the guard. It raises Refused when a call is outside the grant. Works for async functions."""
        name, sig, observing = name or fn.__name__, inspect.signature(fn), self.mode == "observe"
        if any(p.kind not in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY) for p in sig.parameters.values()):
            raise TypeError(f"{name} needs named arguments only, so the grant can name each one")

        def allow(a, k) -> Decision:
            d = self.check(name, dict(sig.bind(*a, **k).arguments))
            if not d.allowed:
                raise Refused(d)
            return d

        def failed(d, error):
            try:
                self._write(Decision(False, "TOOL_FAILED", type(error).__name__, name, d.args), "failed")
            except Exception:
                logging.getLogger("toolgrant").exception("the failure could not be logged")

        # A tool that fails still counts as used. The guard cannot know whether the money moved before the error.
        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def run(*a, **k):
                d = allow(a, k)
                try:
                    return await (fn(*a, **k) if observing else fn(**d.args))
                except Exception as error:
                    failed(d, error)
                    raise
        else:
            @functools.wraps(fn)
            def run(*a, **k):
                d = allow(a, k)
                try:
                    return fn(*a, **k) if observing else fn(**d.args)
                except Exception as error:
                    failed(d, error)
                    raise
        return run

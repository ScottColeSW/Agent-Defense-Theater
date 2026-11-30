"""Tamper-evident decision log: a hash chain, one JSON line per decision.

Each entry holds the hash of the previous entry, so editing or deleting history breaks
the chain at that point. This shows tampering after the fact. It does not prevent it,
and a writer with full control can rebuild the whole chain; see common/decision-log/.
"""
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from .schema import now

GENESIS = "0" * 64


def _digest(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


class DecisionLog:
    def __init__(self, path, observers: Optional[list[Callable[[dict], None]]] = None):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.seq, self.prev = 0, GENESIS
        self._observers: list[Callable[[dict], None]] = list(observers) if observers else []
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    e = json.loads(line)
                    self.seq, self.prev = e["seq"], e["hash"]

    def add_observer(self, fn: Callable[[dict], None]) -> None:
        """Register a read-only callback invoked after each entry is appended."""
        self._observers.append(fn)

    def append(self, *, actor: str, tier: str, delegation: list, action: str, saw: dict, verdict: str, reason: str) -> dict:
        self.seq += 1
        entry = {"seq": self.seq, "ts": now(), "actor": actor, "tier": tier, "delegation": delegation,
                 "action": action, "saw": saw, "verdict": verdict, "reason": reason, "prev": self.prev}
        entry["hash"] = _digest(entry)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self.prev = entry["hash"]
        for obs in self._observers:
            try:
                obs(entry)
            except Exception:
                pass                     # a read-only telemetry observer must never break the run or the log (the entry is already written and hashed)
        return entry

    @property
    def head(self) -> str:
        """The hash to anchor somewhere else (a commit message, a signed note) to catch a rebuilt chain."""
        return self.prev


@dataclass
class Verification:
    ok: bool
    entries: int
    head: str
    first_bad: int = 0
    reason: str = ""


def verify(path) -> Verification:
    path = Path(path)
    prev, n = GENESIS, 0
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            return Verification(False, n, prev, i, "line is not valid JSON")
        if not isinstance(e, dict):
            return Verification(False, n, prev, i, "entry must be an object")
        if e.get("seq") != n + 1:
            return Verification(False, n, prev, i, f"sequence jumps from {n} to {e.get('seq')} (entry removed or reordered)")
        if e.get("prev") != prev:
            return Verification(False, n, prev, e["seq"], "prev hash does not match the entry before it")
        if _digest(e) != e.get("hash"):
            return Verification(False, n, prev, e["seq"], "entry contents do not match its hash (edited)")
        prev, n = e["hash"], n + 1
    return Verification(True, n, prev)


def verify_run(path) -> Verification:
    """Compare saved run evidence with its metadata. Standalone logs use chain verification."""
    path = Path(path)
    result = verify(path)
    suffix = ".decisions.jsonl"
    if not result.ok or not path.name.endswith(suffix):
        return result
    prefix = path.name.removesuffix(suffix)
    meta_path = path.with_name(prefix + ".meta.json")
    if not meta_path.exists():
        return Verification(False, result.entries, result.head, reason="missing run metadata")
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if (result.entries, result.head) != (meta["decision_log_entries"], meta["decision_log_head"]):
            raise ValueError("log disagrees with recorded count or head")
        version = meta.get("evidence_version", 1)
        if version == 2:
            records = path.with_name(prefix + ".jsonl").read_bytes()
            if hashlib.sha256(records).hexdigest() != meta["results_sha256"]:
                raise ValueError("result digest mismatch")
        elif version != 1:
            raise ValueError("unsupported evidence version")
    except (OSError, KeyError, TypeError, ValueError) as exc:
        return Verification(False, result.entries, result.head, reason=str(exc))
    return result

"""A log of every decision, one JSON object per line. Each entry holds the hash of the one before, so an edit shows.

Someone who can rewrite the whole file can also rebuild the chain. To catch that, keep a copy of `head` somewhere else.
One process writes to a log at a time.
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

START = "0" * 64


def _hash(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def verify(path) -> tuple:
    """(True, number of entries, hash of the last one), or (False, line number, what is wrong)."""
    head, n = START, 0
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        try:
            e = json.loads(line)
            if e["seq"] != n or e["prev"] != head:
                return False, n, "an entry before this one was added, removed or moved"
            if e["hash"] != _hash(e):
                return False, n, "this entry was edited"
        except (ValueError, KeyError, TypeError):
            return False, n, "this line is not a log entry"
        head = e["hash"]
    return True, n, head


class DecisionLog:
    def __init__(self, path):
        self.path, self.seq, self.head = Path(path), 0, START
        if self.path.exists():
            ok, n, info = verify(self.path)
            if not ok:
                raise ValueError(f"{self.path} line {n}: {info}. Move the file away before starting a new log")
            self.seq, self.head = n, info

    def __call__(self, entry: dict):
        e = dict(entry, seq=self.seq + 1, time=datetime.now(timezone.utc).isoformat(timespec="milliseconds"), prev=self.head)
        e["hash"] = _hash(e)
        with self.path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(e) + "\n")
        self.seq, self.head = e["seq"], e["hash"]

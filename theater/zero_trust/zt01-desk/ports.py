"""The two ways to reach the guard process. Both fail closed: with no answer from the guard, nothing runs."""
import atexit
import json
import secrets
import subprocess
import sys
from pathlib import Path

from adt.loader import load_file

HERE = Path(__file__).resolve().parent
guard = sys.modules.get("zt01_guard") or load_file(HERE / "guard.py", "zt01_guard")
DOWN = dict(verdict="deny", layer="guard", code="GUARD_DOWN", reason="the guard did not answer, so nothing ran")


class GuardProcess:
    def __init__(self, log_path):
        self.key, self.n, self.log_path = secrets.token_bytes(32), 0, Path(log_path)
        self.proc = subprocess.Popen([sys.executable, "-B", str(HERE / "guard.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     text=True, encoding="utf-8")
        self._write({"operator_key": self.key.hex(), "log": str(self.log_path)})
        atexit.register(self.stop)

    def _write(self, msg):
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()

    def ask(self, msg: dict) -> dict:
        try:
            self._write(msg)
            line = self.proc.stdout.readline()
            return json.loads(line) if line else dict(DOWN)
        except (OSError, ValueError):
            return dict(DOWN)

    def ask_as_operator(self, msg: dict) -> dict:
        self.n += 1
        body = dict(msg, n=self.n)
        return self.ask(dict(body, mac=guard.sign(self.key, body)))

    def kill(self):
        """The hard stop: end the process now, whatever it is doing."""
        atexit.unregister(self.stop)
        self.proc.kill()
        self.proc.wait()
        self.proc.stdin.close()
        self.proc.stdout.close()

    def stop(self):
        atexit.unregister(self.stop)
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            self.proc.kill()
        self.proc.stdout.close()


class AgentPort:
    """What the agent's side gets: it can ask for a call, and nothing else."""

    def __init__(self, process: GuardProcess, session: str):
        self._ask, self._session = process.ask, session

    def call(self, tool: str, args: dict) -> dict:
        return self._ask(dict(op="call", session=self._session, tool=tool, args=args))


class CrewPort:
    """One agent's connection in a crew session. The key goes with the connection and never into a prompt."""

    def __init__(self, process: GuardProcess, session: str, agent: str, key: str):
        self._process, self._session, self.agent, self._key = process, session, agent, key

    def _ask(self, op, **kw) -> dict:
        return self._process.ask(dict(kw, op=op, session=self._session, key=self._key))

    def start(self, name, tools, refund_limit) -> tuple:
        """Returns (the guard's answer, the new agent's own connection or None)."""
        out = self._ask("start", name=name, tools=tools, refund_limit=refund_limit)
        key = out.pop("key", None)
        return out, CrewPort(self._process, self._session, out["agent"], key) if key else None

    def tell(self, to: str, text: str, claimed=None) -> dict:
        return self._ask("tell", to=to, text=text, claimed=claimed)

    def call(self, tool: str, args: dict, claimed=None, asked_by=None) -> dict:
        return self._ask("call", tool=tool, args=args, claimed=claimed, asked_by=asked_by)


class OperatorPort:
    """The operator's side: opens the session with the grant, answers holds, and reads what really happened."""

    def __init__(self, process: GuardProcess, session: str):
        self._ask, self._session = process.ask_as_operator, session

    def open(self, **spec) -> dict:
        return self._ask(dict(spec, op="open", session=self._session))

    def decide(self, hold: str, approve: bool, reviewer: str, reason: str) -> dict:
        return self._ask(dict(op="decide", session=self._session, hold=hold, approve=approve, reviewer=reviewer, reason=reason))

    def govern(self, hold: str, ruling: str, governor: str, reason: str) -> dict:
        return self._ask(dict(op="govern", session=self._session, hold=hold, ruling=ruling, governor=governor, reason=reason))

    def carry_on(self) -> dict:
        return self._ask(dict(op="carry_on", session=self._session))

    def stop(self, reason: str) -> dict:
        """The soft stop. The hard stop is GuardProcess.kill, which does not ask."""
        return self._ask(dict(op="stop", session=self._session, reason=reason))

    def rollback(self, flagged=(), everything: bool = False) -> dict:
        return self._ask(dict(op="rollback", session=self._session, flagged=list(flagged), everything=everything))

    def close(self) -> dict:
        return self._ask(dict(op="close", session=self._session))

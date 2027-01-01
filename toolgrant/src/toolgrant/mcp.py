"""Put a grant in front of any MCP server that talks over standard input and output. No change to the agent or the server.

    toolgrant-mcp --grant grant.json --log decisions.jsonl -- node server.js

The agent sees only the granted tools. Every tools/call is checked, and a refused one never reaches the server. Messages are
parsed and written out again, so the server acts on exactly what was checked. Other request types, such as resources and prompts,
are refused, because the grant says nothing about them.
"""
import argparse
import json
import shutil
import subprocess
import sys
import threading

from .core import MODES, Grant, Guard

PASS = ("initialize", "ping", "tools/list")


class Proxy:
    def __init__(self, guard: Guard):
        self.guard, self.listing, self._lock = guard, set(), threading.Lock()

    def from_agent(self, line) -> tuple:
        """(message for the server or None, message for the agent or None)"""
        try:
            m = json.loads(line)
        except (ValueError, RecursionError):
            return None, self._error(None, -32700, "not valid JSON")
        if type(m) is not dict:
            return None, self._error(None, -32600, "send one message at a time")
        method, mid, observe = m.get("method"), m.get("id"), self.guard.mode == "observe"
        if method == "tools/call":
            if mid is None:                              # no id means no way to answer, so it is not a valid call
                return (m, None) if observe else (None, None)
            p = m.get("params") if type(m.get("params")) is dict else {}
            d = self.guard.check(p.get("name"), p.get("arguments") or {})
            if not d.allowed:
                return None, {"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": f"Refused: {d.reason}"}], "isError": True}}
            return (m if observe else dict(m, params=dict(p, arguments=d.args))), None
        if method == "tools/list" and mid is not None:
            with self._lock:
                self.listing.add(json.dumps(mid))
        known = method in PASS or (type(method) is str and method.startswith("notifications/")) or (method is None and ("result" in m or "error" in m))
        if known or observe:
            return m, None
        return None, self._error(mid, -32601, "the grant covers tools only") if mid is not None else None

    def from_server(self, line):
        """The message for the agent, with tools outside the grant taken out of the list. None when it cannot be read."""
        try:
            m = json.loads(line)
        except (ValueError, RecursionError):
            return None
        if type(m) is dict and "method" not in m:
            with self._lock:
                listed = json.dumps(m.get("id")) in self.listing
                self.listing.discard(json.dumps(m.get("id")))
            r = m.get("result")
            if listed and self.guard.mode == "enforce" and type(r) is dict and type(r.get("tools")) is list:
                r["tools"] = [t for t in r["tools"] if type(t) is dict and t.get("name") in self.guard.grant.tools]
        return m

    @staticmethod
    def _error(mid, code, text) -> dict:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": text}}


def serve(guard: Guard, command: list, agent_in=None, agent_out=None) -> int:
    agent_in, agent_out = agent_in or sys.stdin.buffer, agent_out or sys.stdout.buffer
    proxy, writing = Proxy(guard), threading.Lock()
    server = subprocess.Popen([shutil.which(command[0]) or command[0], *command[1:]], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def send(out, m):
        out.write(json.dumps(m).encode() + b"\n")
        out.flush()

    def answer(m):
        with writing:
            send(agent_out, m)

    def replies():
        for line in server.stdout:
            m = proxy.from_server(line) if line.strip() else None
            if m is not None:
                answer(m)

    t = threading.Thread(target=replies, daemon=True)
    t.start()
    try:
        for line in agent_in:
            if line.strip():
                forward, back = proxy.from_agent(line)
                if back is not None:
                    answer(back)
                if forward is not None:
                    send(server.stdin, forward)
        server.stdin.close()
    except OSError:                                      # the server went away
        pass
    t.join(timeout=30)
    try:
        return server.wait(timeout=5)
    except subprocess.TimeoutExpired:
        server.kill()
        return 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="toolgrant-mcp", description="Put a grant in front of an MCP server.")
    p.add_argument("--grant", required=True, help="the grant file (JSON)")
    p.add_argument("--log", required=True, help="where to write decisions")
    p.add_argument("--mode", choices=MODES, default="enforce", help="observe runs everything and only records")
    p.add_argument("command", nargs=argparse.REMAINDER, help="-- then the command that starts the server")
    a = p.parse_args(argv)
    command = a.command[1:] if a.command[:1] == ["--"] else a.command
    if not command:
        p.error("give the server's command after --")
    return serve(Guard(Grant.load(a.grant), log=a.log, mode=a.mode), command)


if __name__ == "__main__":
    sys.exit(main())

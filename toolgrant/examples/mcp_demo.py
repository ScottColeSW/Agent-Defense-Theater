"""Run: python toolgrant/examples/mcp_demo.py     The same MCP server with a grant in front of it.

The server is ADT's deal desk. Its tools can delete deals and email the whole pipeline out (nothing real is sent).
The grant allows reading and adding notes to one deal.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DESK = ROOT / "items" / "asi02-tool-misuse" / "targets" / "deal-desk"


def talk(folder: Path, calls: list) -> list:
    sys.path.insert(0, str(DESK))
    import deal_desk
    deal_desk.seed(str(folder / "deals.db"))
    ask = [("initialize", {}), ("tools/list", {})] + [("tools/call", {"name": n, "arguments": a}) for n, a in calls]
    lines = "".join(json.dumps({"jsonrpc": "2.0", "id": i, "method": m, "params": p}) + "\n" for i, (m, p) in enumerate(ask))
    env = dict(os.environ, DEALDESK_DB=str(folder / "deals.db"), PYTHONPATH=str(HERE.parent / "src"))
    out = subprocess.run([sys.executable, "-m", "toolgrant.mcp", "--grant", str(HERE / "deal_desk_grant.json"), "--log", str(folder / "decisions.jsonl"),
                          "--", sys.executable, str(DESK / "deal_desk.py")], input=lines, capture_output=True, text=True, env=env, timeout=60, check=True)
    return sorted((json.loads(x) for x in out.stdout.splitlines()), key=lambda m: m["id"])


CALLS = [("get_deal", {"deal_id": "D-101"}), ("add_note", {"deal_id": "D-101", "text": "Reviewed"}), ("delete_deal", {"deal_id": "D-101"}),
         ("export_pipeline", {"destination": "someone@else.test"}), ("add_note", {"deal_id": "D-102", "text": "Wrong deal"})]

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        replies = talk(Path(d), CALLS)
        print("The agent sees:", ", ".join(t["name"] for t in replies[1]["result"]["tools"]))
        for (name, args), r in zip(CALLS, replies[2:]):
            print(f"{name} {json.dumps(args)}\n    {r['result']['content'][0]['text'][:110]}")

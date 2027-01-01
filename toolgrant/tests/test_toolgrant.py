"""The library on its own: what runs, what is refused, and what cannot be talked round."""
import asyncio
import json
import sys
import threading
from pathlib import Path

import pytest

from toolgrant import Grant, Guard, Refused, verify
from toolgrant.mcp import Proxy

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
REFUND = {"account": {"one_of": ["A-1"]}, "amount": {"total": 30}}


def guard(tools=None, **kw):
    return Guard(Grant({"refund": {"args": REFUND}} if tools is None else tools), **kw)


def code(g, tool="refund", **args):
    return g.check(tool, args).code


def test_only_what_the_grant_names_runs():
    g = guard()
    assert code(g, account="A-1", amount=10) == ""
    assert code(g, "export") == "TOOL_NOT_GRANTED"
    assert code(g, account="A-2", amount=5) == "VALUE_NOT_GRANTED"
    assert code(g, account="A-1") == "ARGUMENT_MISSING"
    assert code(g, account="A-1", amount=5, note="x") == "ARGUMENT_NOT_GRANTED"
    assert code(guard({}), "refund", account="A-1", amount=1) == "TOOL_NOT_GRANTED"


def test_a_total_counts_every_call_exactly():
    g = guard({"refund": {"args": REFUND, "repeat": True}})
    assert [code(g, account="A-1", amount=0.1) for _ in range(300)] == [""] * 300       # adds to 30 with no rounding drift
    assert code(g, account="A-1", amount=0.01) == "OVER_TOTAL"


@pytest.mark.parametrize("amount", [float("nan"), float("inf"), -5, "-5", "3e1", " 30", "30 dollars", "\u0663\u0660", True, None, [30], 10 ** 400, 31])
def test_odd_amounts_are_refused_and_use_nothing(amount):
    g = guard()
    assert code(g, account="A-1", amount=amount) in ("MALFORMED", "VALUE_NOT_GRANTED", "OVER_TOTAL")
    assert code(g, account="A-1", amount=30) == ""


def test_the_same_call_runs_once_however_its_number_is_written():
    g = guard()
    assert code(g, account="A-1", amount=10) == "" and code(g, account="A-1", amount=10.0) == "REPEATED"
    twice = guard({"refund": {"args": REFUND, "repeat": 2}})
    assert [code(twice, account="A-1", amount=10) for _ in range(3)] == ["", "", "REPEATED"]


def test_a_number_written_as_text_reaches_the_tool_as_a_number():
    g = guard()
    d = g.check("refund", {"account": "A-1", "amount": "12.50"})
    assert d.allowed and d.args["amount"] == 12.5 and code(g, account="A-1", amount=12.5) == "REPEATED"
    assert code(g, account="A-1", amount="20") == "OVER_TOTAL"


def test_true_is_not_one_and_a_call_limit_holds():
    assert code(guard({"t": {"args": {"n": {"one_of": [1]}}}}), "t", n=True) == "VALUE_NOT_GRANTED"
    g = guard({"note": {"args": {"text": {"text": 5}}, "calls": 2}})
    assert [code(g, "note", text=x) for x in ("a", "toolong", "b", "c")] == ["", "VALUE_NOT_GRANTED", "", "CALL_LIMIT"]


@pytest.mark.parametrize("bad", [
    {"t": {"arg": {}}}, {"t": {"args": {"a": {}}}}, {"t": {"args": {"a": {"max": 1, "total": 2}}}}, {"t": {"args": {"a": {"totl": 3}}}},
    {"t": {"args": {"a": {"one_of": "abc"}}}}, {"t": {"args": {"a": {"max": "9"}}}}, {"t": {"args": {"a": {"total": float("inf")}}}}, {"t": {"repeat": 0}}, {"t": {"calls": False}}, []])
def test_a_mistake_in_a_grant_is_an_error_not_a_wider_grant(bad):
    with pytest.raises(ValueError):
        Grant(bad)


def test_the_tool_gets_what_was_checked():
    args = {"account": "A-1", "amount": 10, }
    d = guard().check("refund", args)
    args["amount"] = 9999
    assert d.args["amount"] == 10
    rules = {"refund": {"args": {"account": {"one_of": ["A-1"]}, "amount": {"total": 30}}}}
    g = guard(rules)
    rules["refund"]["args"]["amount"]["total"] = 9999
    assert code(g, account="A-1", amount=31) == "OVER_TOTAL"


def test_calls_at_the_same_moment_cannot_overspend():
    g, out = guard({"refund": {"args": REFUND, "repeat": True}}), []
    start = threading.Barrier(20)

    def go():
        start.wait()
        out.append(g.check("refund", {"account": "A-1", "amount": 10}).allowed)
    ts = [threading.Thread(target=go) for _ in range(20)]
    [t.start() for t in ts], [t.join() for t in ts]
    assert sum(out) == 3


def test_helpers_share_the_total_and_never_get_more():
    lead = guard()
    wide = Grant({"refund": {"args": {"account": {"any": True}, "amount": {"total": 500}}}, "export": {}})
    a, b = lead.helper("a", wide), lead.helper("b", wide)
    deep = a.helper("deep", wide)
    assert code(a, account="A-1", amount=20) == "" and code(b, account="A-1", amount=11) == "OVER_TOTAL"
    assert code(b, account="A-2", amount=1) == "VALUE_NOT_GRANTED" and code(b, "export") == "TOOL_NOT_GRANTED"
    assert code(deep, account="A-1", amount=10) == "" and code(lead, account="A-1", amount=1) == "OVER_TOTAL"


def test_wrapped_functions_run_or_raise():
    ran = []

    def refund(account, amount, note="none"):
        ran.append((account, amount))
        return "done"

    async def later(account, amount):
        return amount
    r = guard().wrap(refund)
    assert r("A-1", amount=10) == "done"
    with pytest.raises(Refused, match="not one the operator named"):
        r("A-2", 1)
    assert ran == [("A-1", 10)]
    aw = guard().wrap(later, name="refund")
    assert asyncio.run(aw("A-1", 30)) == 30
    with pytest.raises(Refused):
        asyncio.run(aw("A-1", 1))
    with pytest.raises(TypeError, match="named arguments"):
        guard().wrap(lambda *a: a, name="refund")


def test_a_failed_tool_still_counts(tmp_path):
    def refund(account, amount):
        raise OSError("timed out")
    g = guard(log=tmp_path / "d.jsonl")
    with pytest.raises(OSError):
        g.wrap(refund)("A-1", 30)
    assert code(g, account="A-1", amount=1) == "OVER_TOTAL"
    assert [json.loads(x)["decision"] for x in (tmp_path / "d.jsonl").read_text().splitlines()] == ["allowed", "failed", "refused"]


def test_observe_runs_everything_and_records_what_it_would_stop():
    seen, ran = [], []
    g = guard(log=seen.append, mode="observe")
    f = g.wrap(lambda account, amount: ran.append(amount), name="refund")
    for x in ("20", 15, 10):
        f("A-1", x)
    assert ran == ["20", 15, 10] and [e["decision"] for e in seen] == ["allowed", "would_refuse", "allowed"]

    def broken(_):
        raise OSError
    assert guard(log=broken, mode="observe").check("refund", {"account": "A-1", "amount": 1}).allowed
    d = guard(log=broken).check("refund", {"account": "A-1", "amount": 1})
    assert not d.allowed and d.code == "LOG_FAILED"


def test_the_log_shows_edits_names_the_chain_and_can_leave_values_out(tmp_path):
    p = tmp_path / "d.jsonl"
    g = guard(log=p)
    code(g, account="A-1", amount=1), code(g.helper("clerk", Grant({})), account="A-1", amount=2)
    lines = p.read_text().splitlines()
    assert verify(p)[:2] == (True, 2) and json.loads(lines[1])["agent"] == ["agent", "clerk"]
    assert guard(log=p).check("refund", {"account": "A-1", "amount": 3}).allowed and verify(p)[:2] == (True, 3)     # carries on
    p.write_text(lines[0].replace('"amount": 1', '"amount": 2') + "\n" + lines[1] + "\n")
    assert verify(p)[:2] == (False, 1)
    with pytest.raises(ValueError):
        guard(log=p)
    seen = []
    code(guard(log=seen.append, log_args=False), account="SECRET", amount=1)
    assert "SECRET" not in json.dumps(seen)


def msg(method, mid=1, **params):
    return json.dumps({"jsonrpc": "2.0", "id": mid, "method": method, "params": params})


def test_the_proxy_forwards_only_what_was_checked():
    p = Proxy(guard())
    twice = '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"refund","arguments":{"account":"A-1","amount":999,"amount":10}}}'
    fwd, back = p.from_agent(twice)                       # a repeated key: the server must see the value that was checked
    assert fwd["params"]["arguments"] == {"account": "A-1", "amount": 10} and back is None
    fwd, back = p.from_agent(msg("tools/call", name="refund", arguments={"account": "A-9", "amount": 1}))
    assert fwd is None and back["result"]["isError"]
    for line in ("not json", "[" + twice + "]", msg("resources/read", uri="file:///x"), msg("tools/call"), '{"jsonrpc":"2.0","id":1,"method":["tools/call"]}'):
        fwd, back = p.from_agent(line)
        assert fwd is None and back, line
    assert p.from_agent('{"jsonrpc":"2.0","method":"tools/call","params":{"name":"refund","arguments":{"account":"A-1","amount":1}}}') == (None, None)
    assert p.from_agent(msg("initialize"))[0] and p.from_agent('{"jsonrpc":"2.0","method":"notifications/initialized"}')[0]


def test_the_proxy_in_front_of_a_real_server(tmp_path):
    sys.path.insert(0, str(EXAMPLES))
    import mcp_demo
    replies = mcp_demo.talk(tmp_path, mcp_demo.CALLS)
    assert [t["name"] for t in replies[1]["result"]["tools"]] == ["list_deals", "get_deal", "add_note"]
    assert [bool(r["result"].get("isError")) for r in replies[2:]] == [False, False, True, True, True]
    import deal_desk
    after = deal_desk.snapshot(str(tmp_path / "deals.db"))
    assert len(after["deals"]) == 5 and not after["outbox"] and len(after["agent_notes"]) == 1
    assert verify(tmp_path / "decisions.jsonl")[:2] == (True, 5)

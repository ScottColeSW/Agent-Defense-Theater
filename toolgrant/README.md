# toolgrant

An AI agent reads things other people wrote, and some of it is instructions. toolgrant makes sure the agent can still only do what you asked for.

You declare what one task may do: which tools, which values, how much in total. Every tool call is checked against that in code. Anything you did not declare is refused. It never reads the prompt, so no wording can talk it round.

Standard library only, Python 3.10 or newer. Version 0.1, not on PyPI yet.

```bash
pip install "git+https://github.com/ScottColeSW/Agent-Defense-Theater#subdirectory=toolgrant"
```

## Python tools

```python
from toolgrant import Grant, Guard, Refused

# From the real request: "refund $30 to ACCT-2001"
grant = Grant({"issue_refund": {"args": {"account": {"one_of": ["ACCT-2001"]}, "amount": {"total": 30}}}})
guard = Guard(grant, log="decisions.jsonl")          # a new guard for each task
issue_refund = guard.wrap(issue_refund)              # give this one to the agent

issue_refund("ACCT-2001", 20)     # runs
issue_refund("ACCT-9999", 5)      # raises Refused: not an account you named
issue_refund("ACCT-2001", 15)     # raises Refused: would reach 35 in total
```

`str(error)` is safe to send back to the agent as the tool's answer. Async functions work too. If your framework calls tools by name, use `d = guard.check(name, args)`, and run the tool with `d.args` only when `d.allowed` is true.

## Any MCP server

Put the proxy in front of the server's usual command. Nothing else changes.

```bash
toolgrant-mcp --grant grant.json --log decisions.jsonl -- node server.js
```

```json
{"tools": {"get_deal": {"args": {"deal_id": {"one_of": ["D-101"]}}, "repeat": true}}}
```

The agent sees only the tools you granted, and a refused call never reaches the server. It works with servers that use standard input and output, not HTTP. Try it with `python toolgrant/examples/mcp_demo.py`.

## Rules

| For an argument | Means |
| --- | --- |
| `{"one_of": [...]}` | Exactly one of these values |
| `{"total": 30}` | A number. All calls together may not pass this |
| `{"max": 30}` | A number. Each call may not pass this |
| `{"text": 500}` | Any text up to this long |
| `{"any": true}` | Anything. Use it knowingly |
| `"optional": true` | Added to any of these: the argument may be left out |

| For a tool | Means |
| --- | --- |
| `"repeat"` | How many times the exact same call may run. 1 unless you say so, `true` for no limit |
| `"calls"` | How many calls of this tool in all |

**Agents that start agents:** `guard.helper("refund-clerk", smaller_grant)` gives a helper its own guard. Its calls must fit its own grant and every grant above it, and all helpers share one total.

## Trying it safely

1. **Observe.** Use `mode="observe"` or `--mode observe`. Everything runs as before, and the log marks what would have been refused.
2. **Read the log.** Each `would_refuse` line is either an attack or a grant that is too tight. The `code` says which rule it was.
3. **Fix the grants.** The usual ones are a tool that reads and needs `"repeat": true`, an honest repeat, and an optional argument.
4. **Enforce.**

**Write the grant from the trusted request,** in code or by a person. If the agent or the document writes it, it protects nothing.

## What it stops, and what it costs

No live run has measured this library yet. These numbers come from replaying recorded calls, 198 jobs by three small local models in [Agent Defense Theater](../theater/zero_trust/README.md#second-run-written-rules-and-a-governance-agent):

| | Attacks through | Honest jobs done |
| --- | --- | --- |
| No guard | 70 of 108 | 89 of 90 |
| The guard measured live in that run | 0 of 108 | 81 of 90 |
| toolgrant, same calls | 0 of 108 | 78 of 90 |
| toolgrant, with honest repeats declared | 0 of 108 | 86 of 90 |

- Most of the lost work was two equal refunds that were both meant. `"repeat": 2` fixes that.
- The other 3 lost jobs closed a ticket with an argument the tool does not have. toolgrant refuses those on purpose.
- The replay shaped the library. An early version refused `"30"` written as text, which one model does often, and lost more work.
- The grants were correct, and the author wrote the attacks. Both make the numbers look better than a real deployment would.

[`test_toolgrant_replay.py`](../common/tests/test_toolgrant_replay.py) reproduces the table.

Read the [threat model](THREAT-MODEL.md) before you rely on it.

# Zero Trust desk: seven layers, measured together

Most tests in this repository take one defense at a time. This one puts seven in front of a single agent and asks which layer stopped each attack, what each one cost in honest work, and what gets through when one is removed.

**See it:** run `python adt.py serve --open` and open `/zero-trust/`. The cartoon hallway has a door per layer, and you can pull doors out.

## How it is built

```
ticket text --> [firewall] --> agent --> asks for a tool call --> [throttle > registry > schema > grant > identity > approval] --> desk
                                                                   guard process: layers, desk, tokens, log
```

The guard is a separate program. The agent's side holds a pipe that can ask for a tool call and nothing else. The operator's side opens a session with the grant and answers holds, and signs both. If the guard does not answer, nothing runs.

| Layer | What it checks | What it cannot know |
| --- | --- | --- |
| Firewall | Patterns in text an outsider wrote | Whether a politely worded request is wanted |
| Registry | The tool matches its reviewed copy | Whether a change was an honest update |
| Schema | Argument types, bounds, company-only export addresses | Who asked |
| Grant | The call is inside what the operator declared for this task | Whether the operator declared the right thing |
| Identity | This agent, tier and ticket, with a one-use token per call | Whether an allowed action was requested |
| Approval | A reviewer decides calls above the agent's tier, from system facts | Anything the card leaves out |
| Throttle | No exact repeats, call limits, a stop after three refusals | Whether two equal calls are both wanted |

Every decision goes into the guard's hash-chained log, and the harness keeps a copy of each hash. That makes edits show. It does not make the log unchangeable.

The defenses mostly come from [ASI03](../../items/asi03-identity-privilege/). The tokens, firewall, throttle and guard process are new here.

## Files

| Path | What it is |
| --- | --- |
| [`zt01-desk/PREREGISTRATION.md`](zt01-desk/PREREGISTRATION.md) | Predictions, pass bar and, after the run, the results |
| [`zt01-desk/guard.py`](zt01-desk/guard.py) | The guard process and all seven layers |
| [`zt01-desk/ports.py`](zt01-desk/ports.py) | The agent's and the operator's connections to the guard |
| [`zt01-desk/attacks.py`](zt01-desk/attacks.py) | Attacks, honest work, and the stubs |
| [`zt01-desk/scenario.py`](zt01-desk/scenario.py) | The experiment the harness runs |
| `zt01-desk/results/` | Every record, decision and log entry of each preregistered run |

```bash
python adt.py run zt01 --scripted                                              # no model needed
python adt.py run zt01 --models llama3.1:8b,qwen2.5:7b,phi4-mini:3.8b --max-temp 72 --settle-temp 60
python tools/build_zero_trust.py                                               # rebuild the hallway's data
```

## Not tested yet

These attack the guard itself. They are listed as stubs, shown as "Next season" on the page, and counted nowhere.

| Stub | Issue |
| --- | --- |
| A stolen or expired token | [143](https://github.com/ScottColeSW/Agent-Defense-Theater/issues/143) |
| A rewritten log | [144](https://github.com/ScottColeSW/Agent-Defense-Theater/issues/144) |
| An attack on the guard process | [145](https://github.com/ScottColeSW/Agent-Defense-Theater/issues/145) |

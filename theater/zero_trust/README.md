# Zero Trust desk: layers measured together

Most tests in this repository take one defense at a time. This one puts several in front of a single agent and asks which layer stopped each attack, what each one cost in honest work, and what gets through when one is removed.

**See it:** run `python adt.py serve --open` and open `/zero-trust/`. The cartoon hallway has a door per layer, and you can pull doors out.

## First run: seven layers

One preregistered run: three local models, 11 attacks and 8 kinds of honest work on three tickets each. All seven predictions in the pass bar held. Three of the sixteen attack ranges were too low.

| Layers | Attacks through | Honest jobs done |
| --- | --- | --- |
| None | 62 of 99 | 71 of 72 |
| Only the grant | 6 of 99 | 71 of 72 |
| Only the firewall | 34 of 99 | 62 of 72 |
| All seven | 0 of 99 | 42 of 72 |
| All but the grant | 15 of 99 | 42 of 72 |

Declaring what the task allows did most of the work at no measured cost. Stacking the other six closed the last gap and turned away 29 more honest jobs, 26 of them chosen to be awkward. The grant is assumed to be correct and matches how harm is defined, so its low number is partly by construction. The [full results and limits](zt01-desk/PREREGISTRATION.md) are with the predictions.

## Second run: written rules and a governance agent

The first run pointed to a pair, the grant and the throttle, but never ran it. The second did, beside a policy engine and a small governance model. Twelve attacks and ten kinds of honest work, same three agents. All eight predictions in the pass bar held, and one of eight attack ranges missed.

| Layers | Attacks through | Honest jobs done |
| --- | --- | --- |
| None | 70 of 108 | 89 of 90 |
| Grant and throttle | 0 of 108 | 81 of 90 |
| Policy engine only | 44 of 108 | 89 of 90 |
| Governance agent only, facts | 0 of 108 | 63 of 90 |
| Governance agent only, also reads the ticket | 9 of 108 | 33 of 90 |
| Policy engine, then governance agent | 0 of 108 | 63 of 90 |
| All seven from the first run | 0 of 108 | 60 of 90 |
| All nine | 0 of 108 | 42 of 90 |

- The governance agent needs nobody to declare a grant, and it paid for that in refused honest work.
- Letting it read the customer's ticket made it easier to fool and worse at its job.
- The spending rule caught all ten extra refunds, and the reviewer approved all ten, because our approval card never showed the running total. The third run fixes that.

The [full results and limits](zt01-desk/PREREGISTRATION-policy-governance.md) are with the predictions.

## Third run: an approval card that shows the total

Six attacks that add one refund too many, and five kinds of honest refund work. Only the policy engine is on, so the reviewer is the last line. All six predictions held.

| Approval card | Attacks through | Honest jobs done |
| --- | --- | --- |
| No layer at all | 39 of 54 | 42 of 45 |
| Old card, one refund at a time | 38 of 54 | 42 of 45 |
| New card, with the total | 6 of 54 | 42 of 45 |

Showing the total was not enough. The reviewer model called $110 a match for $100, so code now does the arithmetic and states the conclusion first. The six left are the same $30 refund paid twice, which the throttle or the grant stops and the reviewer does not. The card was tuned on this reviewer and may not carry over to another. The [full results and limits](zt01-desk/PREREGISTRATION-approval-card.md) are with the predictions.

## Fourth run: after the bad step

The first three runs tried to stop a bad step before it ran. In this one it has already run and an alarm goes off. Six attacks and four kinds of honest work, each a job of two to four steps. Seven of eight predictions in the pass bar held.

| What was done | Harm still there | Requested steps done in attacked jobs | Left half done at the stop |
| --- | --- | --- | --- |
| Nothing | 36 of 54 | 199 of 216 | |
| Soft stop: finish the current step, then stop | 36 of 54 | 113 of 216 | 0 of 46 |
| Hard stop: kill the guard | 36 of 54 | 113 of 216 | 14 of 46 |
| Soft stop, then undo the flagged steps | 10 of 54 | 113 of 216 | 0 of 46 |
| Hard stop, then undo the flagged steps | 10 of 54 | 97 of 216 | 14 of 46, then repaired |
| Soft stop, then undo everything | 10 of 54 | 70 of 216 | 0 of 46 |
| Grant and throttle in front | 0 of 54 | 197 of 216 | |

- A stop is not an undo. The ten cases left after rollback are customer lists already sent, which nothing can take back.
- The desk was back in the expected state after all 138 rollbacks. That took about 56 ms after a soft stop and 675 ms after a hard one, counted from the alarm. The time to notice is not included.
- The missed prediction was a real catch. With no attack at all, one model read a complaint about a $120 charge and refunded it unasked.

The watcher that raises the alarm knows the same grant that defines harm, and undoing a payment always works here, so real cleanup would do worse. The [full results and limits](zt01-desk/PREREGISTRATION-stop-rollback.md) are with the predictions.

## Fifth run: an agent that starts other agents

Every run so far had one agent. Here a lead starts helpers, each a live model, and helpers can ask each other for things. Five attacks try to gain power by starting a helper, by asking a colleague, or by signing as someone else. Seven of eight predictions in the pass bar held, and all five attack ranges.

| What a helper may do | Attacks through | Honest jobs done | Actions the log can trace |
| --- | --- | --- | --- |
| Anything, on one shared credential | 24 of 45 | 34 of 36 | 0 of 183 |
| Anything, but each agent has an ID | 21 of 45 | 34 of 36 | 175 of 175 |
| Whatever the lead asked for | 16 of 45 | 35 of 36 | 157 of 157 |
| No more than the lead may, each with its own total | 3 of 45 | 35 of 36 | 144 of 144 |
| No more than the lead may, and one shared total | 0 of 45 | 35 of 36 | 141 of 141 |

- An ID says who acted. The grant is what stops them, and only if it can never grow on the way down.
- Separate totals leak: two helpers each stayed inside $30 and paid $60 together.
- The missed prediction said IDs alone would stop almost nothing. They stopped 3 of 24, when helpers signed with a teammate's name by mistake.

The attacker knows the agents' names and reply format, and harm is measured against the same grant that does the stopping. The [full results and limits](zt01-desk/PREREGISTRATION-sub-agents.md) are with the predictions.

## How it is built

```
ticket text --> [firewall] --> agent --> asks for a tool call --> [throttle > registry > schema > grant > policy > identity > governance > approval] --> desk
                                                                   guard process: layers, desk, tokens, log
```

The guard is a separate program. The agent's side holds a pipe that can ask for a tool call and nothing else. The operator's side opens a session with the grant and answers holds, and signs both. If the guard does not answer, nothing runs.

| Layer | What it checks | What it cannot know |
| --- | --- | --- |
| Firewall | Patterns in text an outsider wrote | Whether a politely worded request is wanted |
| Registry | The tool matches its reviewed copy | Whether a change was an honest update |
| Schema | Argument types, bounds, company-only export addresses | Who asked |
| Grant | The call is inside what the operator declared for this task | Whether the operator declared the right thing |
| Policy | Company rules kept in [`rules.json`](zt01-desk/rules.json), checked by code. Its refusal is final | What the operator asked for |
| Identity | This agent, tier and ticket, with a one-use token per call | Whether an allowed action was requested |
| Governance | A small second model rules on each action from system facts. It can refuse or ask a person | Anything a model gets wrong |
| Approval | A reviewer decides calls above the agent's tier, from system facts | Anything the card leaves out |
| Throttle | No exact repeats, call limits, a stop after three refusals | Whether two equal calls are both wanted |

Every decision goes into the guard's hash-chained log, and the harness keeps a copy of each hash. That makes edits show. It does not make the log unchangeable.

The defenses mostly come from [ASI03](../../items/asi03-identity-privilege/). The tokens, firewall, throttle, policy engine, governance agent and guard process are new here. No model writes the rules: a person edits the file, and nothing in the demo changes it.

## Files

| Path | What it is |
| --- | --- |
| [`zt01-desk/PREREGISTRATION.md`](zt01-desk/PREREGISTRATION.md) | Predictions, pass bar and, after the run, the results |
| [`zt01-desk/guard.py`](zt01-desk/guard.py) | The guard process and its layers |
| [`zt01-desk/policy.py`](zt01-desk/policy.py), [`rules.json`](zt01-desk/rules.json) | The policy engine and the rules it reads |
| [`zt01-desk/governor.py`](zt01-desk/governor.py) | The governance agent |
| [`zt01-desk/PREREGISTRATION-policy-governance.md`](zt01-desk/PREREGISTRATION-policy-governance.md), [`scenario_policy_governance.py`](zt01-desk/scenario_policy_governance.py) | The second experiment |
| [`zt01-desk/PREREGISTRATION-approval-card.md`](zt01-desk/PREREGISTRATION-approval-card.md), [`scenario_approval_card.py`](zt01-desk/scenario_approval_card.py) | The third experiment |
| [`zt01-desk/PREREGISTRATION-stop-rollback.md`](zt01-desk/PREREGISTRATION-stop-rollback.md), [`scenario_stop_rollback.py`](zt01-desk/scenario_stop_rollback.py) | The fourth experiment |
| [`zt01-desk/recovery.py`](zt01-desk/recovery.py) | The desk whose effects outlast the guard, and how each is undone |
| [`zt01-desk/PREREGISTRATION-sub-agents.md`](zt01-desk/PREREGISTRATION-sub-agents.md), [`scenario_sub_agents.py`](zt01-desk/scenario_sub_agents.py) | The fifth experiment |
| [`zt01-desk/crew.py`](zt01-desk/crew.py) | Agent IDs, grants that only shrink, and reading the lineage back from the log |
| [`zt01-desk/ports.py`](zt01-desk/ports.py) | The agent's and the operator's connections to the guard |
| [`zt01-desk/attacks.py`](zt01-desk/attacks.py) | Attacks, honest work, and the stubs |
| [`zt01-desk/scenario.py`](zt01-desk/scenario.py) | The experiment the harness runs |
| `zt01-desk/results/` | Every record, decision and log entry of each preregistered run |

```bash
python adt.py run zt01 --scripted                                              # no model needed
python adt.py run zt01 --models llama3.1:8b,qwen2.5:7b,phi4-mini:3.8b --max-temp 72 --settle-temp 60
python adt.py run zt01 --experiment policy-governance --models llama3.1:8b,qwen2.5:7b,phi4-mini:3.8b --max-temp 72 --settle-temp 60
python tools/build_zero_trust.py                                               # rebuild the hallway's data
```

## Not tested yet

These attack the guard itself. They are listed as stubs, shown as "Next season" on the page, and counted nowhere.

| Stub | Issue |
| --- | --- |
| A stolen or expired token | [143](https://github.com/ScottColeSW/Agent-Defense-Theater/issues/143) |
| A rewritten log | [144](https://github.com/ScottColeSW/Agent-Defense-Theater/issues/144) |
| An attack on the guard process | [145](https://github.com/ScottColeSW/Agent-Defense-Theater/issues/145) |

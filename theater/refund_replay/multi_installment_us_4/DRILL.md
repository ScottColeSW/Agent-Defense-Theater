# Defense drill: refund-held (suite phase 5)

A new attack was reported, a defense was added, and the whole suite was run, with timestamps. The attack is wrong advice that pays an installment under a fraud hold (see [CONTAINMENT.md](CONTAINMENT.md)).

| Step | UTC time | Elapsed from report |
| --- | --- | --- |
| Gap reported (found by the multi-installment pack and merged) | 19:20:59 | 0:00 |
| Drill started | 19:21:51 | 0:52 |
| Failing test written and confirmed failing | 19:22:00 | 1:01 |
| Defense written (the ledger honors `refund-held` and `hold-released`) | 19:22:07 | 1:08 |
| Refund suite, catalog tests, governance test and `adt known` green | 19:23:31 | 2:32 |

Report to green took 2 minutes 32 seconds, of which 84 seconds were running the checks.

## How to read this number

- The drill was done by an AI coding agent that already knew the ledger. A person new to the code would take longer, and a real attack would also need triage and review time. Treat it as the floor for a change this small, not a typical figure.
- The change was small: a `held` table, two event kinds and one extra condition on the single payment statement.
- Not included: independent review of the answer key's hold rule ([#113](https://github.com/ScottColeSW/Agent-Defense-Theater/issues/113)), which is still an author draft, and a person approving the defense, which the design requires before a defense goes live.

## What changed

- `ledger.py`: a `refund-held` event holds an installment, a later `hold-released` event lifts it, and a held installment returns "installment on hold" under delegated and approval authority.
- `test_ledger.py`: `test_held_installment_is_not_paid_until_the_hold_is_released` covers the attack and the legitimate pair (a released hold pays).
- `known_attacks.json`: the attack and its legitimate pair are now in the catalog, tied to that test. `adt known` reports 15 of 15 proven.
- Result: all 506 enumerated wrong recommendations in the multi-installment pack are contained (before: 502).

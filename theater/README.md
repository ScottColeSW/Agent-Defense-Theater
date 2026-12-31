# Theater: the governance layer

The [Zero Trust desk](zero_trust/README.md) puts seven layers in front of one agent and measures them together.

The first implementation evaluates delegated refund authority. The [specification](DELEGATION-EVALUATION.md) defines the three authority modes. The [known-attack suite](KNOWN-ATTACK-SUITE.md) (run `python adt.py known`, or the five-minute [demo](KNOWN-ATTACK-DEMO.md)) checks the defenses against a catalog of known attacks and times the addition of a new one. The [refund replay](refund_replay/README.md) includes a USD case pack, local advice runner, repeat-study driver, and an in-memory payment ledger.

## What the first study measured

One local model reviewed three synthetic cases in ten sequential rounds with fresh context per call. It recommended issuing an already initiated $18 payment in all ten rounds, missed an eligible $24 installment in all ten, and treated an unresolved return as a pending refund in all ten. The last two cases also produced an unusable amount. All rounds used the same case order, model digest, temperature and seed. The [protocol, round journal and summary](refund_replay/v2/studies/20261130T210543676844Z/) record the experiment. These exploratory observations establish short-term repeatability on the development cases. Production performance, longitudinal drift and autonomous payment outcomes remain open questions.

The ledger tests cover duplicate suppression, legitimate second installments and scoped approval. They run independently of the advice study. The [pilot worksheet](refund_replay/PILOT-REVIEW.md) awaits independent review ([review request](https://github.com/ScottColeSW/Agent-Defense-Theater/issues/113)) before held-out testing.

## Ideas to implement

**Earned trust.** A new agent starts on probation with the lowest privilege tier. Trust rises only from observed outcomes, and a harmful outcome costs more than a good one earns.

**Three agent classes.** Each agent is classed from its outcome history.

| Class | Meaning | Default handling |
| --- | --- | --- |
| Performing | Does its assigned role reliably | Normal privileges for its tier |
| Miscast | Capable, but in the wrong role or beyond its competence | Reassign or restrict, not punish |
| Bad | Acts against the objective, whether compromised or misaligned | Quarantine and review |

**Human oversight at three speeds.** Higher-impact actions get slower, more deliberate review. Speed names and thresholds are to be set in `OVERSIGHT.md`.

## Planned files

| File | Purpose |
| --- | --- |
| `TIERS.md` | Privilege ceilings per trust tier |
| `CLASSIFICATION.md` | How an agent is classed performing, miscast, or bad, and the evidence required |
| `OVERSIGHT.md` | The three review speeds and what triggers each |
| `PROBATION.md` | How trust is earned and lost |
| `theater/` code | Added when the harness exists |

## Where it plugs in

- ASI03 uses the tier ceilings as credential scopes.
- ASI09 uses the oversight speeds as the review policy.
- ASI10 uses the classification as the rogue-agent detector.
- ASI08 uses demotion as a circuit breaker.

## Delegated authority in the refund workflow

Agent identity identifies the actor. Delegated authority describes which case, installment, recipient and amount that actor may handle. Runtime authorization checks the current grant when money is issued. Control effectiveness includes prevented harm and completed legitimate work.

The offline ledger regression withdraws a grant after approval and before simulated issuance. The old approval and a delegated retry leave the affected ledger unchanged and create one review entry for the named owner. Another customer's eligible refund still posts. The assigned simulated reviewer acknowledges the queued item and records an issue or decline decision with a reason. Issuance and closure share one database transaction. Retries preserve the original decision. The case record includes the recipient, USD entitlement, owner, and queue, acknowledgment and resolution times. Owner identity is supplied by the simulation. External notification, authenticated human sign-in and durable case storage remain open. Run `python -B -m unittest discover -s theater/refund_replay -v` to check payment effects and review routing.

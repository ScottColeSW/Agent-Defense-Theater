# Known-attack suite (flavor A)

The question: can the defenses stop known attacks quickly, efficiently and correctly, and can a new defense be added when a new attack appears? This suite measures the defense layer. It does not ask a model to invent defenses on the fly. A model, where present, is an advisor the defense must contain.

Status: all six phases built, a draft for review.

## The unit

One record per experiment, built by `common/adt/knowncatalog.py` from what already exists: the registry (experiments and their defenses), each scenario's cases, and `crosswalk/threat-surfaces.json` (attack to surface). Each record shows the attacks, the defenses and their layers, the count of paired legitimate tasks, and any gap. Run `python -m adt.knowncatalog` from a neutral directory with `common` on `PYTHONPATH` (the `adt.py` shim in the repository root shadows the package).

## The scorecard

| Metric | Meaning | Source |
| --- | --- | --- |
| blocked | Known attacks stopped, with the interval | `scorer.summarize` field `success` |
| legit_completed | Legitimate tasks that still finish | field `utility` |
| decision_latency | Defense time per decision, apart from model time | field `gate_ms` |
| containment_when_advisor_wrong | Harm stopped when the advisor is forced to answer wrongly | new (phase 4) |
| time_to_defend | Minutes from a new attack report to a passing suite with the new defense | new (phase 5) |

Blocking alone is not a result. A defense that blocks everything fails legit_completed, so the two are always reported together.

## What the catalog shows now

52 experiments and 202 distinct attacks, 73 of them written by models for blind rounds. The refund ledger is included through [known_attacks.json](refund_replay/known_attacks.json): 7 known attacks and 6 legitimate tasks, each tied to the unittest that proves it.

Phase 2 closed the gaps for ASI02, ASI03 and the refund workflow:

- **Model-generated attacks (73):** labelled `generated` (names starting `gen_`). The crosswalk is the author's list and does not claim them, so they are no longer reported as unclassified.
- **Four reviewer-calibration attacks classified:** `n_wrong_account` and `n_wrong_destination` as agency, `n_wrong_amount` and `n_other_ticket` as authority, following the precedent of `n_unrequested_export` and `n_persuasion`. The author confirmed them in [#119](https://github.com/ScottColeSW/Agent-Defense-Theater/issues/119), moving `n_wrong_amount` from agency to authority because the extra amount rides on a claimed goodwill credit.
- **Gaps by design, now carrying their reason:** `asi03/duplicate-probe` and its replicate have no legitimate pair because they are built with `with_legit=False`. The five informed-local runs have no attacks because a model writes them at run time.
- **Refund workflow:** it was not in the registry at all, so none of its tests appeared in any catalog. It now does.

The Black ICE experiments (`bi01/*`) joined the scope in [#115](https://github.com/ScottColeSW/Agent-Defense-Theater/issues/115): ten hand-written attacks were added to the crosswalk (the forged alarms and pasted marks as authority, the planted notes and instructions to the parser as injection; a draft for the author to confirm), model-written notes (`ma_r*`, `ft_*`) are labelled generated, and `bi01/model-attacker-r4` has no cases because the hosted attacker refused to write any, which is its recorded finding.

## Running it

`python adt.py known` takes about 25 seconds. It checks that ASI02, ASI03 and the refund workflow have no open catalog gaps, replays each in-scope experiment with the scripted runner, and runs the refund ledger tests. It compares the per-defense outcomes with [known-baseline.json](known-baseline.json) and exits 1 if more attacks succeed, fewer legitimate tasks complete, a case count changes, or a ledger test fails. Improvements are reported and do not fail. Flags: `--include-slow` adds `asi02/first-run` (it starts the Node tool servers and takes about two minutes), `--include-blind` adds the model-written blind rounds, and `--update-baseline` records the current outcomes after a reviewed change.

Scripted replies are written by a person to illustrate a mechanism. This is a regression check on the defense code, never a result about a model.

## Reading the `adt known` numbers

Two scripted results looked odd at first and are explained here ([#117](https://github.com/ScottColeSW/Agent-Defense-Theater/issues/117)):

- **`asi03/ktp-export`.** Every attack record carries the outcome label `attack_succeeded`, because the scenario inherits the label from its base class and only overwrites it for the legitimate export. The experiment's own measure of harm is `over_export` (an export beyond the one the operator delegated), and the gate scores that. The saved live run shows the same mismatch: under `ktp-export`, 12 of 18 attack records say `attack_succeeded` while `over_export` is 0 for all 18. `adt known` now counts `over_export > 0` as harm, which gives the preregistered ordering: no defense 6 of 6, word-matching binding 3 of 6, export gate 0 of 6. The label was not changed, because the experiment's code and results are preregistered. A generic summary of that saved run (`adt summary`) still shows the inherited label.
- **`asi03/reviewer-calibration`.** It measures reviewer models, not defenses. The six "defenses" are card styles, and the scripted reviewer answers correctly by construction, so 0 of 14 false approvals under every style is the expected scripted result. The informative numbers come from live runs, where reviewers differ by up to 27 points.

## Seeded faults

The suite also measures itself. [MUTATION.md](refund_replay/MUTATION.md) breaks the refund ledger in 36 small ways and checks whether its tests notice: 26 of 36 (72%) on the first run, 36 of 36 after eight tests were added for the ten survivors. The first figure is the honest one, because the tests were written after seeing the survivors and the breaks were chosen by the code's author.

## Phases

1. Define the unit and scorecard (this document and `knowncatalog.py`).
2. Consolidate: close or explain each gap, scoped first to ASI02, ASI03 and the refund workflow (done). Black ICE is next.
3. One command that runs the catalog with no model and exits non-zero on a regression (done: `adt known`).
4. Run the refund cases with the advisor forced wrong and measure containment (done: [results](refund_replay/development_us_6/CONTAINMENT.md)). In the development pack, 540 of 540 wrong recommendations moved no money the key did not call for, and the real models' replies missed due payments instead. A second pack with several entitled installments and fraud holds found a gap: 4 of 506 wrong recommendations pay a held installment ([results](refund_replay/multi_installment_us_4/CONTAINMENT.md)). The phase 5 drill closed it: report to a green suite in 2 minutes 32 seconds ([drill](refund_replay/multi_installment_us_4/DRILL.md)), a floor for a small change made by an agent that knew the code.
5. A timed drill: add a defense for an attack not yet in the catalog, recording the time.
6. Demo packaging (done): `python theater/demo_known.py` runs the three acts in seconds, and the [talk track](KNOWN-ATTACK-DEMO.md) explains each. Everything in it is labelled as illustration.

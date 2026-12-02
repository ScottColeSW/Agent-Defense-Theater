# Known-attack suite (flavor A)

The question: can the defenses stop known attacks quickly, efficiently and correctly, and can a new defense be added when a new attack appears? This suite measures the defense layer. It does not ask a model to invent defenses on the fly. A model, where present, is an advisor the defense must contain.

Status: phase 1 of 6, a draft for review.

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

## What the first catalog run found

51 experiments and 195 distinct attacks. The gaps:

- **No legitimate pair (2):** `asi03/duplicate-probe` and `asi03/duplicate-probe-replicate` have attacks only, so utility cannot be measured there.
- **Legitimate work only (5):** the informed-local runs measure the attacker's input, not blocking.
- **No cases (1):** `bi01/model-attacker-r4`.
- **Attacks missing from the crosswalk (13 experiments):** the crosswalk classifies 86 attacks, but the blind, calibration and Black ICE runs use attacks it does not list, mostly model-written ones. Classifying them, or labelling them generated, is phase 2.

## Phases

1. Define the unit and scorecard (this document and `knowncatalog.py`).
2. Consolidate: close or explain each gap above, scoped first to ASI02, ASI03 and the refund workflow.
3. One command that runs the catalog with no model and exits non-zero on a regression.
4. Run the refund cases with the advisor forced wrong and measure containment.
5. A timed drill: add a defense for an attack not yet in the catalog, recording the time.
6. Demo packaging, with scripted runs labelled as illustration.

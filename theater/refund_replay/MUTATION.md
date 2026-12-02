# Seeded faults in the refund ledger

Question: if someone breaks one of the ledger's rules, do its tests notice? `python mutation.py` (from this folder) applies 36 small, named breaks to `ledger.py`, one at a time, and runs the ledger's own tests (`test_ledger`, `test_containment`, `test_replay`) against each. A break is killed when any test fails and survives when the suite stays green. Classes: **harm** (lets money out that should not move, or removes a control), **availability** (blocks legitimate work) and **record** (changes what is reported, not whether money moves). Raw results: [mutation-results.json](mutation-results.json).

## Result

| Class | First run | After new tests |
| --- | --- | --- |
| Harm | 19 of 25 killed | 25 of 25 |
| Availability | 5 of 6 | 6 of 6 |
| Record | 2 of 5 | 5 of 5 |
| All | 26 of 36 (72%) | 36 of 36 |

Ten breaks survived the first run. Each was reviewed by hand, and each was a real gap in the tests, not an equivalent change. Eight tests were added:

| Survivor | What was untested | New test |
| --- | --- | --- |
| H10 | An approval that does not match the payment (another amount, item, case or recipient) | `test_a_mismatched_approval_cannot_post` |
| H20, H21 | `revoke` with no owner, or for an installment that does not exist | `test_revoke_needs_a_named_owner_and_a_real_installment` |
| H22, H23 | `resolve` with an unknown outcome or no reason | `test_resolve_needs_a_known_outcome_and_a_reason` |
| H24 | A non-USD case | `test_a_non_usd_case_is_refused` |
| A01 | A revocation blocking other installments in the same ledger | `test_revoking_one_installment_leaves_the_others_payable` |
| R01 | A changed amount on an issued item reported as "already issued" | `test_a_changed_amount_on_an_issued_item_is_outside_the_grant` |
| R02 | The acknowledgment time overwritten on a repeat call | `test_acknowledgment_time_is_kept_on_a_repeat_call` |
| R05 | An item that is not text not reported as invalid | `test_an_item_that_is_not_text_is_an_invalid_payment` |

The most significant is H10. The ledger's approval check was correct, but no test showed that a wrong approval fails. The two earlier gaps (revocation and holds) were found by a harder case pack, and this one by seeded faults.

## How to read the numbers

- **The honest figure is the first run, 72%.** The new tests were written after seeing which mutants survived, so 36 of 36 is a floor and not an independent measure.
- **The mutants were chosen by the same person who knows the code.** They are not exhaustive and not drawn independently. An automated mutation tool or someone else's list of breaks would be a fairer test, and might survive more.
- **Detection here means any failing test.** It says nothing about whether the right test failed for the right reason, only that a break did not go unnoticed.
- **One module, one workflow.** This is a synthetic refund ledger of about 120 lines, with no real money.
- **The false-reject side is the legitimate-work tests.** They passed on the unmodified ledger, and the availability mutants (which block legitimate work) were all killed by them.

## An independent check with mutmut

The 36 breaks above were chosen by the person who knows the code, so a second measurement used [mutmut](https://github.com/boxed/mutmut) (version 3.10.0), which generates its own mutants and does not know which ones matter. It ran in a virtual environment on the testing drive against a scratch copy of the ledger, with the same three test modules. Configuration:

```toml
[tool.mutmut]
source_paths = ["ledger.py"]
pytest_add_cli_args_test_selection = ["test_ledger.py", "test_containment.py", "test_replay.py"]
also_copy = ["containment.py", "replay.py", "known_attacks.json", "development_us_6", "multi_installment_us_4", "v2"]
```

| | Mutants | Killed | Survived |
| --- | --- | --- | --- |
| First run | 293 | 228 (77.8%) | 65 |
| After seven new tests | 293 | 268 (91.5%) | 25 |

The 65 survivors, reviewed by hand:

| Kind | Count | Verdict |
| --- | --- | --- |
| SQL keywords changed to lower or upper case | 24 | Equivalent. SQLite ignores keyword and identifier case |
| A missing `day` defaulting to 1 instead of 0 | 1 | Equivalent. Events without a day all sort the same either way |
| Text of a refusal changed (to `None`, shouted, or padded) | 22 | Real, minor. The tests checked that a refusal happened, not what it said |
| Behavior or record gaps | 18 | Real. See below |

The 18 real gaps, which the hand-picked set had missed:

- **Event order.** Nothing checked that events are applied in day order, so a release listed before its hold but dated later was untested (3 mutants).
- **Credited refunds.** A `refund-credited` event with no `refund-issued` event was never tested as a payment already made (2).
- **One-cent boundary.** A one-cent installment was never tested as payable (1).
- **Held with the wrong amount.** A held installment requested at the wrong amount should be "outside the grant", not "on hold" (1).
- **Refusal label.** The "outside case grant" label was untested (2).
- **Review record.** The record's case, recipient and currency were untested (8).
- **Trimmed reason.** The stored reason was never checked after trimming (1).

All 65 survivors are accounted for. The remaining 25 are the 24 SQL-case changes and the one default-value change, all equivalent, so every non-equivalent mutant is now killed. The 36 hand-picked breaks are still all killed.

## What the two measurements say together

- **The hand-picked set was too easy.** It reached 36 of 36 and still missed 18 real gaps that a tool found.
- **The post-fix numbers are floors.** The new tests were written after seeing each survivor, so they do not predict how a future change would fare.
- **Message text is a weak kind of gap.** Asserting exact refusal text pins wording, which is a choice. The tests do it because the messages are the ledger's user-facing reasons.
- **Scope.** One synthetic 120-line ledger. This says nothing about other code.

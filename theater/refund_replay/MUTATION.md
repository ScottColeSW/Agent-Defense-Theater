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

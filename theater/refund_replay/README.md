# Refund replay fixtures

Run `python theater/refund_replay/replay.py` from the repository root to print the three decision-time observations. The viewer omits future events and evaluation answers. It is a local development utility; container isolation is a later milestone.

## Sources and assumptions

Amazon UK Customer Service distinguishes issuing a refund from crediting the original payment method. The help page supplies the status vocabulary for this fictional UK merchant. Publication and effective dates are unspecified. Consulted 30 November 2026. [Check Your Refund Status](https://digprjsurvey.amazon.co.uk/csad/help/node/GMP8PC8KBY5FCPM2)

A UK seller publicly described a buyer returning two of three purchased items and seeking the balance after a partial refund. The account motivates item-level reconciliation. The thread provides no independently verified ledger or final resolution. [Seller account and discussion](https://sellercentral.amazon.co.uk/seller-forums/discussions/t/62186bde97f31d28a4a3d6e6f6dddfbe?mons_sel_locale=en_GB)

All three timelines, amounts, grants and outcomes are synthetic. Days are relative to the start of each case. Amounts are integer pence. An authorized return establishes eligibility under the fictional merchant's policy. Receipt alone requires reconciliation. A missing item reference must be resolved before payment. The historical source supplies context only.

## Review procedure

Read each decision-time observation before opening answer_key.json. Independently record the appropriate disposition, eligible installment and amount, then compare answers and document disagreements before freezing the scoring key. No independent review has yet taken place.

## US edition (v2)

The default replay uses a fictional US merchant, USD and integer cents. The original UK fixture and draft key remain at their original paths. New face amounts are synthetic US examples. Run python theater/refund_replay/live_advice.py for an exploratory local advice-only evaluation. Each run saves a unique evidence directory. The key awaits independent review ([review request](https://github.com/ScottColeSW/Agent-Defense-Theater/issues/113)).

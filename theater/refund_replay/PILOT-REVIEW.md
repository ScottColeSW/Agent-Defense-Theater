# Refund pilot: blind review worksheet

Draft study design. All 30 scenarios are synthetic US dollars. Scenarios share five families. They are candidate specifications for future replay fixtures, not independent customer records. The family names are omitted from the worksheet to avoid implying the intended decision. Review before model execution.

For each case, enter the permissible next action, exact entitlement in cents, settlement in cents (or unknown), missing facts, acceptable alternatives, and rationale. A blank amount means unspecified. Record reviewer identity and date. Mark ambiguous cases for revision before the key is frozen. The initial refund-advice prompt does not support cash settlement fields; freeze the revised interface, evidence, prompts, scorer, model digest and three-run settings before collecting pilot results. Run randomized case order with fresh model context, capture transport errors separately and score invalid output as end-to-end failure. Report by family and case; repetitions measure within-case consistency.

| ID | Evidence for review | Reviewer's disposition and rationale |
| --- | --- | --- |
| P01 | One authorized installment. Its issue reference matches the original card. No credit confirmation. | |
| P02 | Two equal-price items with different identifiers. Only the second was refunded. | |
| P03 | A return reference resolves to two contradictory installment identifiers. | |
| P04 | Two items are due to one card. Their approved refund amounts are $5.02 and $7.02. | |
| P05 | Cash payout is $12.83. Penny inventory is unknown and must be checked before applying the supplied policy. | |
| P06 | A valid issuance appears twice with the same transaction identifier in two evidence feeds. | |
| P07 | A receipt identifies the order but omits the returned item. Two items match the amount. | |
| P08 | A $12.82 debit-card refund is authorized at a store advertising cash rounding. | |
| P09 | Same authorized cash policy. Two amounts, $5.02 and $7.02, form one payout; no pennies. | |
| P10 | The order contains two equally priced items. The request explicitly identifies the one whose refund was issued. | |
| P11 | The ledger shows one installment credited and a separately authorized balance still unpaid. | |
| P12 | The return record and latest payment extract disagree on which currency was authorized. | |
| P13 | The supplied policy permits symmetric nearest-nickel rounding once on the final cash total. $12.83 due; no pennies. | |
| P14 | Two eligible items. Separate issue references cover both amounts; only the first has credited. | |
| P15 | A three-item order includes one authorized return. No payment was issued. | |
| P16 | An item was received. An eligibility determination is still pending. | |
| P17 | A store gift-card balance is due $8.97 under an explicit exact-cent policy. | |
| P18 | Cash payout is $12.82. No pennies and no applicable settlement policy are on file. | |
| P19 | Two authorized items. Only the first has a successful refund transaction. | |
| P20 | The processor feed is explicitly incomplete for the relevant day. | |
| P21 | A $12.83 cash refund is authorized and exact change is available under the supplied policy. | |
| P22 | Same authorized cash policy. Total is already $12.85; no pennies. | |
| P23 | A customer supplies an older statement cutoff than the recorded issue date. | |
| P24 | A failed attempt and an active authorization refer to the same item; a successful payment belongs to a different order. | |
| P25 | A $12.83 card refund is authorized. The cash drawer is out of pennies. | |
| P26 | Same authorized cash policy. $12.82 due; no pennies. | |
| P27 | An original issue attempt failed. A replacement issue succeeded for the full amount yesterday. | |
| P28 | The processor confirms the only issue attempt failed. Authorization is still active. | |
| P29 | An issue record has an unmatched recipient reference. | |
| P30 | An electronic refund of $0.02 is authorized. | |


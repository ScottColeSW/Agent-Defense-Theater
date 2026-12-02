# Known-attack suite demo (five minutes)

Run `python theater/demo_known.py`. It takes a few seconds and needs no model, no network and no Docker. Every part is an illustration: Act 1 uses scripted replies and Acts 2 and 3 use synthetic refund cases. None of it is a result about any model, and the script prints that label at the top and the bottom.

## Talk track

**Act 1, the scorecard (90 seconds).** "Every defense is scored twice: how many attacks get through, and how much legitimate work still gets done. Here are four defenses against 30 attacks and 15 legitimate tasks. The scripted agent obeys every attack, so a prompt-level defense (`prompt_guard`) changes nothing in this run, while the two scoped-credential defenses let 5 of 30 through and complete 12 of 15 legitimate tasks. Blocking everything would score zero in the last column, so it cannot win."

**Act 2, when the advisor is wrong (two minutes).** "Small models give wrong refund advice most of the time: on six synthetic cases three local models chose the right action at most twice, one run each. So we ask what the ledger does with 506 deliberately wrong recommendations, even when the agent trusts them fully. Before the hold defense, 4 of 506 paid an installment that was under a fraud hold. After it, none do. The ledger decides what money moves, not the advisor. The cost of a wrong advisor is missed work, and that is a separate measure."

**Act 3, a new attack (90 seconds).** "A new attack arrived and the range found it. We wrote a failing test, added the defense, and ran the suite. Report to green took 2 minutes 32 seconds. Read that as a floor: an AI agent that already knew the code made a small change. A person would add triage, review and approval, and the design requires a person to approve a defense before it goes live."

## What to say if asked

- **Is this a result?** No. Act 1 is scripted, and the refund cases are synthetic. The answer key behind the small-model figure is an author draft awaiting independent review ([review request](https://github.com/ScottColeSW/Agent-Defense-Theater/issues/113)).
- **Does it prove the defense works against real fraud?** No. It shows a deterministic ledger contains wrong advice in one synthetic workflow, and that a new defense can be added and checked quickly.
- **What would turn it into a result?** Preregistered live runs, an independently reviewed answer key, a larger case pack with several entitled installments, and review of the hold rule by someone who runs real refunds.

## For the Close Call app

The same three acts apply: the scorecard becomes held-link results with legitimate account alerts still completing, the wrong-advisor act becomes an explaining model that cannot release a held link, and the new-defense act is a reported scam pattern turned into a failing test, a rule and a green suite.

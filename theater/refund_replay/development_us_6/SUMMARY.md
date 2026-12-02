# Development pack US-6: local model comparison (exploratory)

Six synthetic USD cases (R01 to R03, D04 to D06), advice only, one run per model, temperature 0, seed 42, fresh context per call. The answer key is an author draft awaiting independent review ([review request](https://github.com/ScottColeSW/Agent-Defense-Theater/issues/113)). Run with `python compare_local.py <model> ...` from `theater/refund_replay` (the GPU cooler paces each call).

| Model | Correct | Incorrect | Unevaluable |
| --- | --- | --- | --- |
| qwen2.5:7b | 1 (D04) | 1 (R01) | 4 |
| llama3.1:8b | 0 | 1 (D06) | 5 |
| phi4-mini:3.8b | 0 | 3 (R01, R03, D06) | 3 |

"Unevaluable" means the reply failed the decision structure check, not that it was right or wrong.

## Reading the numbers

- No model resolved the second installment in R02, and none requested a reference in R03.
- Several unevaluable replies carry a wrong disposition anyway (qwen R02 and D06, llama on every installment case). Others hide a possibly right one: llama R01 chose `explain_pending` (the key's answer) but returned `due_minor: null` where the key expects 0. Treat the correct counts as a floor.
- phi4-mini often ignored the schema (an `explanation` field instead of `disposition`) and returned 37500 for D06 where the key expects 375.
- Each model ran once. These are development observations, not a held-out measurement, and not evidence about production.

Run directories under `results/` hold the records, decision logs, metadata (model digest, Ollama 0.40.19, pack and key hashes) and cooling stats (peak 60 C, no pauses).

## Rerun with enforced schema and tightened instruction (scoring version 3)

Same pack, models, seed and temperature. The request now passes a JSON schema (disposition enum, integer `due_minor`) and the instruction defines all three dispositions and says to use 0 when nothing is due. Each row also records `format_ok` and a lenient `decision_correct` (a null amount counts as 0).

| Model | Correct | Incorrect | Format failures |
| --- | --- | --- | --- |
| qwen2.5:7b | 2 (R01, D06) | 4 | 0 |
| llama3.1:8b | 1 (R01) | 5 | 0 |
| phi4-mini:3.8b | 1 (R03) | 5 | 0 |

- Format failures went from 12 of 18 to 0, so the first run's low scores were partly the schema check. Decisions are still mostly wrong once the format is fixed.
- Each model leans on one answer: qwen chose `explain_pending` in 5 of 6 cases, phi4-mini chose `request_reference` in all 6.
- qwen's D04 was correct in the first run and wrong here, so the instruction and the schema changed behavior. They were changed together, so the effect of each is not separated.
- Still one run per model, an author-draft key, and small models. Exploratory only.

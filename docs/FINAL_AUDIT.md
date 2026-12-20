# ToolForge | Final technical audit

**20 December 2026** · Baseline [23e062e](https://github.com/NikshayGoyal/ToolForge/commit/23e062e5527ba0e9ed7dd8f4f9ef20518bf9816f). This review supersedes the [pre-test plan](REVIEW.md). Keep the frozen experiment. Close the release as a paired study of proposed calls and a local validator after the review branch passes CI. No model or scoring change was made during this audit.

## What the experiment answers

Can a small adapted model produce a single correct JSON call with less generated text than the same model with a strong prompt? On the selected synthetic distribution the answer is yes on average. There is insufficient evidence for better choice among multiple tools. The practical use is offline regression testing and inspecting proposed read-only calls. No customer outcome, real account access, cost reduction or uptime was measured.

The baseline used the same catalog, prompt, non-thinking template, greedy decoding, 256-token ceiling and JSON stopping as the adapter. A pilot changed 41/96 to 63/96 through prompting, then to 67/96 through stopping. LoRA 375 tied 67/96. LoRA 490 scored 66/96. The small difference cannot diagnose overfitting. The 402 other development cases yielded 239 vs 248, with an interval crossing zero. A longer prompt fell to 243. Preserve those negative findings and the [experiment ledger](EXPERIMENTS.md).

## New checks on frozen predictions

Run `python -m toolforge.check_results` then `python -m toolforge.diagnostics`. Both use Python 3.12 standard library. These are descriptive comparisons on spent test data. The only primary endpoint is strict exact match. No multiplicity correction or new model selection was applied.

| Endpoint | Base | Step 375 | Change in pp | 95% grouped interval, pp |
|---|---:|---:|---:|---:|
| Strict, all | 302/497 | 324/497 | +4.43 | +0.82 to +7.99 |
| Strict, one candidate | 135/230 | 152/230 | +7.39 | +1.98 to +12.72 |
| Strict, multiple candidates | 167/267 | 172/267 | +1.87 | −3.02 to +6.82 |
| Equal numeric values | 325/497 | 343/497 | +3.62 | 0.00 to +7.25 |
| Valid structure and right tool | 469/497 | 463/497 | −1.21 | −3.78 to +1.23 |

Each delta is 100 times the mean paired difference. Strict equality canonicalizes object order and whitespace but preserves array order and distinguishes 5 from 5.0. Numeric equality keeps booleans distinct. Resample connected groups within each slice with replacement 5,000 times using seed 42. Each draw divides the sum of differences by the number of rows sampled. This weights cases, not groups, equally. The primary analysis has 295 groups. The exact McNemar calculation doubles the lower binomial tail for 33 of 88 discordant pairs (p = 0.0246). Treat it as secondary because related requests may be dependent. Neither calculation quantifies training-seed variability.

**Where the 22 came from.** Of 55 wins, 47 corrected wrong arguments and eight corrected a wrong tool. Of 33 losses, 27 became argument errors, two switched to a wrong tool and four became malformed. Both models missed 140 cases. This is primarily an argument fidelity result. On reversing 64 multi-tool catalogs the adapter lost five hits and gained one. Order sensitivity remains.

| Argument misses, disjoint buckets | Base | Step 375 |
|---|---:|---:|
| Numeric representation only | 23 | 19 |
| Other differences with identical top-level keys | 107 | 85 |
| Only extra keys in the key-set difference | 31 | 16 |
| Only missing keys in the key-set difference | 6 | 17 |
| Both extra and missing keys | 0 | 2 |
| Total | 167 | 139 |

Buckets are computed from stored predictions with the [private replay](REPRODUCE.md). A key difference can coexist with a value error. No labels were repaired. The rise in omissions deserves more attention than another prompt-length experiment.

**Operational trade-off.** Input was 198,659 tokens per arm. Output fell 35,876 → 25,542, a 28.8% reduction, but combined tokens fell only 4.41%. Median / p95 / p99 generation in seconds changed from 2.06 / 7.89 / 10.40 to 1.82 / 6.56 / 12.62. The nearest-rank p99 is the fifth slowest of 497 observations. The base ran first on one T4. Decoding includes Python stopping overhead and excludes loading, prompt tokenization and network time. These measurements cannot support an end-to-end speed guarantee.

**Gate risk.** Of 462 accepted adapter calls, 138 disagreed with the reference. Type checks removed two mismatches. The offline retry recovered 11 additional matches, added 16 accepted mismatches and increased total tokens by 6.10% over base. Relative to abstaining on these cases, the incremental benefit must exceed 16/11 times the cost per wrong call even before compute. Keep retry off. A mismatch is a benchmark outcome, not a measured harm.

## Data and training integrity

- Rebuilt 11,300 rows and 4,975 deduplicated single-call examples. Split sizes 3,980 / 498 / 497. The 44% retention rate excludes no-call and multi-call situations. A 2,561-row training component and the change from 23.2% to 46.3% one-tool catalogs limit generalization.
- Normalized queries and dot/slash tool families never cross partitions. An additional scan found no shared alphanumeric-only queries or identical target description-plus-parameter fingerprints. Fourteen test questions reached 0.60 nearest-training character 5-gram Jaccard, maximum 0.725. The threshold is exploratory. Paraphrases, aliases and pretraining overlap remain possible.
- The frozen parser misreads 17 training, three development and zero test catalog entries in the dict dialect. This count covers retained examples only. Keep historical membership fixed. The separate modern reader supports this dialect. Re-audit rejected rows and nested duplicate literals before changing the corpus.
- Notebook 07 masks prompt tokens and averages mean assistant JSON plus EOS loss per example within groups of eight, with five in the last group. The LoRA update is (32/16)BA on query and value matrices. The 112 FP32 tensors contain 28 × 16 × (2048 + 2048 + 2048 + 1024) = 3,211,264 weights. A T4 processed 3,917 examples in 490 groups, including a zero-LR first group. Checkpoint 375 had seen 3,000 examples. One seed and rank were tested. The adapter archive does not support exact optimizer resume.

## Engineering changes and acceptance

| Priority | Observed issue | Resolution and evidence |
|---|---|---|
| Must fix | Summary equality missed invalid metadata, scope, types and timing | Validate individual records, aligned groups and input lengths, subset membership, disjoint development/test groups and numeric consistency. Five altered fixtures previously passed and now fail. Split checks survive Python optimization. |
| Must fix | Malformed request values could produce HTTP 500 | Return 422 with field and error type only. Reject blank fields and preserve proposed JSON. Invalid Unicode and non-finite input regressions are covered. |
| Must fix | A valid ID next to b-22 or B22 could show a preview | Block ambiguous tokens without silently repairing an ID. A conservative match can suppress a valid result. Replayed 24 historical synthetic outputs unchanged. This narrow rule cannot recognize arbitrary identifiers or establish intent. |
| Must fix | Stale CI text and partial raw replay | Linked the original run and added archive digest, raw-to-public row and summary checks. Preserved all historical result files. Windows wrapper now returns explicit success/failure codes. |
| Should improve | Aggregate scores hid case mix, timing tails and failure transitions | Added public diagnostics and private overlap and error counts. Both run on CPU without inference. A synchronized fake backend now tests 429, continued health and recovery. |

The 23 original tests and 11 new tests run under `python -m unittest discover -s tests -v`. The raw replay independently regrades 1,878 development and 1,122 reserved outputs using the shared scorer. These are repeated measurements. Public CI cannot reconstruct the private text. The Docker image serves the validator, while the optional one-worker inference path uses a model lock. The synthetic wrong-intent example deliberately shows the limit of schema and ID validation. No database or model-generated code is needed for the two lookups.

## Research boundary and stop rule

[ToolACE](https://arxiv.org/abs/2409.00920) supplies synthetic supervision. [LoRA](https://arxiv.org/abs/2106.09685) makes the small trainable budget practical. The [Qwen model card](https://huggingface.co/Qwen/Qwen3-1.7B) documents thinking controls. Greedy decoding is a controlled choice here. [BFCL](https://proceedings.mlr.press/v267/patil25a.html) motivates broader function and relevance tests. [τ-bench](https://arxiv.org/abs/2406.12045) evaluates interactions and final state. [JSONSchemaBench](https://arxiv.org/abs/2501.10868) separates constraint support, efficiency and quality. Stopping on a parseable object does not enforce a grammar. None of those external evaluations was run here.

**Defer** a new baseline or training run unless the claim changes. For a real workflow, collect independent examples with unavailable tools, omitted facts and competing intents. Compare rules, native tool formatting and the current model. Measure wrong previews, abstention, completion and end-to-end latency with randomized order. Freeze costs before evaluation. Do not introduce a hosted endpoint, live integrations, an agent framework or a database without a concrete user requirement and authorization model.

# ToolForge | Held-out evaluation

**20 December 2026.** Use checkpoint 375 as the leading candidate for this exact single-call benchmark. Keep the base comparator and the validator. Do not treat a passing call as permission to act.

## Primary result

The executed Notebook 13 cell sources match the frozen notebook after stripping surrounding whitespace. Its completed ZIP passed integrity checks. The CPU audit rebuilt the split from the pinned ToolACE source, checked IDs, targets and configuration metadata, and regraded 994 original outputs plus 128 reordered outputs. This is a regrade of saved generations, not a second inference run.

| Metric | Base | LoRA 375 |
|---|---:|---:|
| Exact calls | 302/497 (60.76%) | 324/497 (65.19%) |
| Correct tool with valid structure | 469 | 463 |
| Wrong arguments with correct tool | 167 | 139 |
| Wrong tool | 15 | 9 |
| Invalid JSON or structure | 13 | 25 |
| Input tokens | 198,659 | 198,659 |
| Output tokens | 35,876 | 25,542 |
| Median generation ms | 2,058.88 | 1,818.50 |
| P95 generation ms | 7,886.68 | 6,559.58 |

The primary metric requires the right tool and exact canonical JSON arguments. Of 497 paired requests, 269 were correct for both models, 55 improved, 33 regressed and 140 missed for both. The improvement was 4.43 percentage points. Two-sided exact McNemar p = 0.0246 assuming independent pairs. Resampling 295 connected components together in 5,000 paired draws gave a 95% percentile interval of +0.82 to +7.99 pp. This interval describes variation across groups, excluding training-seed and external-domain uncertainty.

The output count fell 28.80% (grouped interval 26.52–30.91%). Total input plus output fell 4.41%. Median and p95 generation were 11.68% and 16.83% lower in this fixed-order run. Latency includes the stopping check and excludes model load, tokenization and HTTP. These figures do not measure total service cost or Windows CPU performance.

## What changed

| Catalog size | Base hits | Adapter hits | Net |
|---|---:|---:|---:|
| Single tool | 135/230 | 152/230 | +17 |
| Multiple tools | 167/267 | 172/267 | +5 |

The multi-tool subset improved by 1.87 pp (27 wins and 22 losses, exploratory p = 0.568). Avoid general claims of better tool selection. When equivalent integer and floating values count alike, exact hits rise to 325 and 343 respectively. The primary score is unchanged.

Reversing catalog order on the same 64 multi-tool prompts reduced base hits from 44 to 38 and adapter hits from 46 to 42. The adapter had one win and five regressions. These perturbations are paired probes, not extra independent test questions.

## Secondary diagnostics

The original gate accepted 462 adapter outputs, including 324 matches and 138 mismatches. The deeper validator accepted 460, retaining the same matches. The gate alone cannot verify argument meaning.

An offline simulation retried 35 gate failures using saved base outputs. Of 27 additional accepted calls, 11 matched and 16 missed. Eight requests remained rejected. Counting those as misses gives 335/497 (67.40%). The two passes used 218,461 input and 30,369 output tokens, 6.10% more combined tokens than base alone. This is secondary replay, not measured live routing performance. Keep retry off by default until the cost of an incorrect action versus refusal is specified.

## Release and interview notes

- Both scorecards are reproducible from redacted measurements with python -m toolforge.check_results. The raw test archive SHA-256 is 38f86e549b35f503c802bba837e38c935adcc0eb87a2618866c174e9f09b85d5.
- This is a reserved subset of one synthetic corpus. The model was forced to propose a single call. Results do not establish execution correctness, abstention or transfer to unfamiliar APIs.
- Use a new independently authored evaluation for further optimization. Include absent tools, ambiguous identifiers, missing arguments and several catalog permutations. Preserve all historical scores.
- The Docker Desktop validator passed HTTP checks. A separate Windows CPU preview with Q8_0 and 112 LoRA tensors returned three expected lookups and blocked one ambiguous request. These four demonstrations are separate from the held-out benchmark. [Release CI](https://github.com/NikshayGoyal/ToolForge/actions/runs/50643783717) passed for the original commit. See the [final audit](FINAL_AUDIT.md) for subgroup intervals, p99 and validation limits. No weights or raw user prompts are included.

### Resume wording

- Fine-tuned Qwen3-1.7B with 3.21M trainable LoRA parameters on a single T4 using assistant-only supervision.
- Improved strict tool-call exact match from 60.76% to 65.19% on 497 held-out ToolACE cases, reducing output tokens by 28.8%.
- Built a FastAPI tool-call sandbox and paired evaluation suite with schema checks and catalog-order perturbations.

The full training epoch processed 3,917 rows. The selected checkpoint had seen 3,000. Lead an interview with that selection decision and the difference between strict match and successful execution.

> **Historical pre-test review.** The pending items and provisional resume language below refer to the earlier milestone. [Final report and resume wording](HELDOUT.md) supersede them.

# ToolForge · Technical review

20 December 2026. Development evidence only. See the accompanying reproduction guide for commands.

## ToolForge technical review

A small model can produce shorter tool calls. The harder question is whether those calls deserve to be used. This review separates the evidence for each claim.

| Measure | Base | Step 375 | Interpretation |
| --- | --- | --- | --- |
| Strict matches | 239 / 402 | 248 / 402 | Nine more matches. Uncertain effect. |
| Generated tokens | 25,970 | 18,228 | 29.81% fewer, excluding final EOS. |
| Total logged tokens | 184,061 | 176,319 | 4.21% fewer before any retry. |
| Accepted by original gate | 392 | 376 | The adapter loses coverage. |
| Accepted but mismatched | 153 | 128 | Schema checks leave substantial error. |

### Decision for the project

Keep the original compact prompt, JSON-aware stopping, base comparator and step 375. Keep the adapter as an efficiency candidate. The evidence does not justify advertising an accuracy win, equivalence, autonomous operation or production readiness.

### What sets this work apart

The strongest contribution is the evaluation design and the counterexamples it exposes. You can show a genuine negative experiment, isolate output formatting from semantic quality, and demonstrate how a valid-looking call can select the wrong record.

### Where to invest next

Finish the frozen evaluation. Then measure outcomes on a narrow workflow with missing information and wrong-intent cases. Compare a deterministic baseline. Another tuning run needs evidence that training can fix a specific failure.

> Release status • Local demonstration and development audit verified. No Notebook 13 results were available. The 497 reserved examples have no reported score here. A Docker recipe is included, but the container build and public deployment are unverified.

## What the audit reproduced

The reviewed system consisted primarily of standalone notebooks and run archives. The new package adds shared evaluation code and a local demo. The following results have different levels of evidence.

| Evidence | Check performed | Boundary |
| --- | --- | --- |
| Source data | Rebuilt 11,300 input records from the pinned SHA-256 snapshot. Recovered the same 4,975 retained IDs and split membership. | Membership verified. Semantic independence is unproven. |
| Training | Recomputed 3,980 prompt and label lengths, training order and 402 prompt lengths. Verified adapter digests and 490 logged groups. | No new T4 training or bitwise replication. |
| Development | Rescored 1,878 stored outputs using rebuilt references. Checked the 187-row review set and both gate summaries. | Seven 96-case arms and three 402-case arms. Repeated questions. |
| Live inference | Loaded actual base and adapter on CPU. Ran 24 synthetic generations and a real API request. | Local BF16 smoke checks, separate from the FP16 benchmark. |
| Engineering | 23 automated tests, a synthetic held-out archive test, two browser widths and an offline measurement replay. | Local only. No load, cloud or long-duration test. |

### Corrections to earlier reporting

The full run processed 3,917 examples. Step 375 saw 3,000. The logged first group used a zero learning rate. An optimizer step count is not a count of nonzero parameter changes. A first-turn sample can also contain dialogue pasted into a user message.

### What the repository preserves

The CPU auditor reconstructs the old behavior, including its known edge cases. A corrected reader and deeper checks are separately identified. The archived notebooks and benchmark scores have not been rewritten to make new code look better.

> Verification path • toolforge/audit.py → results/development.json. The command python -m toolforge.check_results reproduces the main comparison from non-text row measurements without downloading model weights.

## What prior work changes

This is a focused review of primary sources. It identifies which comparisons matter and which claims the present experiment cannot support. No external leaderboard scores are claimed.

- [ToolACE · ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/663865ea167425c6c562cb0b6bcf76c7-Abstract-Conference.html) · Synthetic tool supervision provides a practical starting point. Shared generation conventions can inflate apparent transfer. Keep it for development and add independent schemas later.

- [LoRA · ICLR 2022](https://openreview.net/forum?id=nZeVKeeFYf9) · Low-rank updates make limited-memory training practical. A small trainable fraction says little about decode cost. Measure prompts, generated tokens and elapsed time separately.

- [Qwen3-1.7B model card](https://huggingface.co/Qwen/Qwen3-1.7B) · Record template and thinking settings. The current custom JSON contract tests model compliance with our interface. A native tool-template comparator would answer a different question.

- [BFCL · ICML 2025](https://proceedings.mlr.press/v267/patil25a.html) · Structural checks and multiple function-calling regimes motivate evaluation beyond a single canonical target. Test irrelevant tools and alternative valid arguments before claiming generality.

- [API-Bank · Li et al.](https://arxiv.org/abs/2304.08244) · Separating retrieval, planning and API calling clarifies scope. ToolForge receives the catalog. It does not retrieve APIs or coordinate a plan.

- [τ-bench · Yao et al.](https://arxiv.org/abs/2406.12045) · Task-state evaluation and repeated trials motivate independent outcome checks. The two-tool fixture is a small first step. It has no multi-turn policy model.

- [JSONSchemaBench · Geng et al.](https://arxiv.org/abs/2501.10868) · Constraint coverage, efficiency and response quality require separate measurement. JSON stopping is weaker than grammar-constrained decoding. Benchmark the latter only if structure failures justify it.

- [SelectiveNet · ICML 2019](https://proceedings.mlr.press/v97/geifman19a) · Rejecting hard cases changes the population. Report coverage and accepted risk together. The project uses deterministic gates, with no learned confidence estimator.

- [Dror et al. · ACL 2018](https://aclanthology.org/P18-1128/) · Choose a statistical comparison consistent with paired observations. Resample linked examples together as a sensitivity analysis. Avoid treating post-selection results as confirmatory.

> Industrial use case • Draft a typed call for a bounded read-only workflow and show exactly why a proposal was blocked. User demand, acceptable error rates, and willingness to pay remain unvalidated.

## The split is reproducible but uneven

The original parser retained 44.0% of the source rows. Conclusions apply to the retained first assistant responses, conditional on a single known tool call.

| Partition | Rows | Connected groups | Largest group | One tool |
| --- | --- | --- | --- | --- |
| Training pool | 3,980 | 1,352 | 2,561 | 924 • 23.2% |
| Development | 498 | 291 | 28 | 225 • 45.2% |
| Reserved | 497 | 295 | 7 | 230 • 46.3% |

### Trace the denominator

Among 11,300 rows, 5,009 were parsed single calls. Removing 34 duplicates left 4,975. The rest comprised 3,945 multi-call examples, 1,365 non-call or clarification candidates and 981 parse or schema rejections, including 735 unread catalogs. Those exclusions can skew difficulty.

### What grouping guarantees

Union rows sharing a case-folded, whitespace-normalized query or any tool-name prefix split at a dot or slash. Assign the resulting connected components as units. The original algorithm considers all catalog entries, so common distractors connect otherwise unrelated tasks.

### Hidden difficulty

A single component comprises 64.3% of the training pool. Exact grouping misses aliases, near duplicates and paraphrases. The 402-case comparison has 193 one-tool prompts. On the remaining 209, correct tool plus valid structure was 194 for base and 198 for LoRA. Exact matches were 128 and 133.

### Defects worth fixing

The legacy reader misinterprets type=dict without a required field. I found 17 affected training and 3 development catalog entries, including 2 and 1 target tools respectively. The new parser handles this case separately. The audit preserves old membership. The legacy Python-literal parser also needs duplicate nested-key detection before any new data release.

> Next dataset version • Manually review a stratified sample of parser rejects. Compare normalized schema and query fingerprints across training and development. Build a separate challenge split if needed. Never rebalance the current test set after looking at results.

## Why the current training run is enough

The chosen model fits a T4 and supports a controllable JSON interface. Results justify studying quality per token. They do not show this is the optimal model size, adapter rank or dataset.

### Parameterization

For a target weight W, use W′ = W + (α / r) B A. Here r = 16 and α = 32. The 28 layers adapt query and value projections only. The budget is 28 × 16 × [(2,048 + 2,048) + (2,048 + 1,024)] = 3,211,264 trainable parameters, about 0.186% of the PEFT model total.

### Objective and weighting

Mask the prompt labels with −100. Optimize next-token cross-entropy over the assistant JSON and EOS. Each example contributes its mean target loss, then each accumulation group averages those means. This gives equal example weight within a group. A token-weighted objective would emphasize long structured targets.

| Choice | Evidence and trade-off |
| --- | --- |
| Training pool | Exclude 62 sequences over 1,024 tokens and one unsupported relative-date reference. Retain nonliteral conversions. Long inputs remain a coverage risk. |
| Optimization | AdamW, zero weight decay, peak 0.0001, 25 warmup steps, linear decay, norm clip 1.0. Batch one × eight, last group five. One shuffled epoch. |
| Resources | One T4, FP16 frozen weights, FP32 trainable weights, checkpointing. 5.12 GiB peak allocated vs 13.92 GiB reserved. Logged loop about 30 minutes. |
| Checkpointing | Save adapters at 125, 250, 375 and 490. Validation selection used the pilot. No optimizer-state recovery or independent training seeds. |

### Why loss was misleading

The mean loss across the first and last 25 groups fell from 1.469 to 0.039. These contain different examples. Most tokens describe predictable syntax. A lower training loss can coexist with wrong argument values. The one-case decline at the final snapshot cannot establish overfitting.

> Decision • Retain rank 16 and the current base until an independent evaluation identifies a bottleneck. No evidence currently justifies a larger model, reinforcement learning or a multi-agent design.

## What actually drove the gains?

The pilot used 32 prompts each with one, two and three or more available tools. It guided selection. The later 402 cases have a different mix and should be compared only within their own experiment.

| Pilot arm | Exact / 96 | Invalid JSON | Decision |
| --- | --- | --- | --- |
| Initial base | 41 | 38 | Reference for prompt work |
| Compact instruction | 63 | 10 | Keep |
| Plus JSON stopping | 67 | 2 | Frozen base comparator |
| LoRA 125 | 55 | 4 | Reject |
| LoRA 250 | 61 | 2 | Reject |
| LoRA 375 | 67 | 2 | Study efficiency |
| Final LoRA | 66 | 1 | No accuracy advantage |

### The strongest pilot effect was output discipline

The compact instruction fixed 24 cases and regressed on two. Stopping added four wins and no losses, with paired p = 0.125. The 26 extra strict matches from 41 to 67 cannot be attributed to LoRA.

### Counterfactual parser check

Parsing just the first JSON object would give 63, 68 and 68 matches for the first three arms. All 38 invalid initial outputs had trailing content. This is a diagnostic, not an alternative production parser. Blindly accepting a prefix could hide another proposed action.

### The later prompt experiment failed

On the same 402 development questions, the longer instructions added 22,914 input tokens and lost five net matches (one win, six losses). Preserve the original. This experiment reused reviewed examples and cannot supply independent confirmation.

> Missing comparator • On new development cases, compare the current custom format with the pinned native Qwen tool template and a compact serializer. Use identical catalogs, token limits, scoring semantics and per-request timing. Keep only a measured win.

## Accuracy, precision and computation

A strict hit requires valid JSON, no duplicate keys, exactly the three protocol fields, action=call, the correct tool and canonical argument equality. Object-key order and whitespace outside strings are ignored.

| 402 fresh-at-selection cases | Base | LoRA 375 |
| --- | --- | --- |
| Strict exact | 239 / 402 | 248 / 402 |
| Tool plus valid structure | 383 / 402 | 382 / 402 |
| Correct tool, differing arguments | 144 | 134 |
| Numeric sensitivity hits | 255 | 259 |
| Generated / input tokens | 25,970 / 158,091 | 18,228 / 158,091 |
| Median / p95 generation ms | 1,976 / 6,445 | 1,776 / 5,084 |

### Uncertainty

33 wins and 24 losses imply (33 − 24) / 402 = +2.24 pp. The two-sided exact McNemar test doubles the lower binomial tail on the 57 discordant pairs, p = 0.289. A 5,000-draw paired percentile bootstrap resampling 260 connected groups gives −1.33 to +5.91 pp. It cannot capture seed or domain variation.

### Which differences matter?

If 5 and 5.0 count alike, while preserving booleans and array order, the nine-case advantage shrinks to four. This sensitivity check does not replace strict scoring. Semantic equivalence depends on the API.

### What fewer tokens means

Among 386 pairs where both outputs parsed, logged counts were 23,276 vs 16,298. Retokenizing canonical JSON produced 16,498 vs 16,289. Among 262 identical canonical pairs, raw counts differed by 3,795. The bootstrap interval for overall output-token reduction is 27.88% to 31.63%.

> Timing caveat • Generation includes Python stopping checks and CPU synchronization. It excludes loading, tokenization, service overhead and network time. Base always ran first. Measure per-stage and end-to-end latency with randomized model order before making a speed guarantee.

## Which failures are actionable?

Of the adapter’s 154 strict misses on 402 development cases, 134 had the correct tool and mismatched arguments. A stronger structural check cannot correct an ambiguous instruction.

| Mismatch category | Base | LoRA | Likely intervention |
| --- | --- | --- | --- |
| Same keys, values differ | 90 | 91 | Verify units, dates and nested content |
| Numeric representation only | 16 | 11 | Schema-aware diagnostic |
| Extra top-level keys only | 30 | 17 | Check optionality and defaults |
| Missing keys only | 8 | 11 | Require evidence or ask for details |
| Both added and missing | 0 | 4 | Check names and tool ambiguity |

### Four reference-level counterexamples

ToolACE 2008 asks for the past year with no reliable date anchor in the query. 6756 uses 5% with an underspecified numeric convention. 8043 differs by a space in a coordinate string. 8347 omits a nonrequired layer flag while the reference supplies false. None can safely be resolved with a global normalization rule.

### The original gate is partly guaranteed to look good

The intake already rejects unknown keys and missing required labels. Exact matches therefore pass the same checks by construction. Zero exact matches blocked is primarily a consistency check. Of 376 accepted LoRA proposals, 128 still missed. A deeper type and enum validator rejected three more mismatches. It cannot detect a wrong but valid ID.

### New experiment • one bounded retry

If the adapter fails the original gate, consult the base once. Otherwise retain the proposal. Reject if both fail. The replay retried 26 cases, regained 11 exact calls, admitted 14 new mismatches and abstained once. It recovered errors but reduced accepted precision from 65.96% to 64.59%.

> Trade-off • 259/402 unconditional hits vs 248 for the adapter. 20,876 output tokens and 171,327 input tokens. Total tokens rose 4.42% over base. A stricter retry trigger required 29 retries for the same 259 hits. Keep the simple retry experimental and default it off.

## A small service with an explicit boundary

The implementation separates benchmark truth, proposal validation and a domain-specific read-only preview. No table of targets is available to the live routing decision.

### Research path

Pinned ToolACE file → immutable legacy parser → grouped membership → candidate JSON → strict grade and paired comparison. A CPU verifier rejects incomplete runs, mismatched IDs, incompatible configuration, altered labels and inconsistent order-test summaries. It checks internal consistency, not provenance of an untrusted run.

### Serving path

FastAPI → two fixed synthetic tools → optional local Qwen + verified adapter → structural gate → optional base call → nested checks → explicit order-ID match → in-memory preview. One process and a lock protect adapter toggling. Busy requests receive 429. Disabled inference returns 503. No external action is dispatched.

### Live test with actual weights

I ran six answerable requests and six incomplete, ambiguous or unknown-ID probes for each model on CPU. All 12 straightforward lookups returned the expected values. Both models silently picked one ID for two multi-order requests. Requiring a single explicit matching ID blocked all four misleading previews. These are authored fixtures, not an external accuracy benchmark.

### A remaining failure is visible in the demo

A status request and a delivery-date request can use the same ID. A valid call to the wrong endpoint passes the ID rule. The hand-written Wrong intent example demonstrates this. Do not claim that the model itself learned abstention or that the gate checks authorization.

### Engineering review

The shared modules, archive hashes, CPU tests and text-free replay reduce drift. A real model API request returned HTTP 200. Chromium checks covered desktop and mobile widths. A clean Python environment passed 23 tests. Docker build, remote CI and concurrent GPU load are still unverified.

> Keep the service local • No database, vector index, credentials, orchestration framework or real tool integration is needed to test this question. For real accounts, require an independent authorization check before any lookup and review data retention and request limits.

## Release gates in execution order

The estimates below are planning ranges for one contributor with working hardware. Each gate has a stop condition. A negative result is publishable if its limits are stated.

### P0 • Preserve the primary result  /  implemented

Inputs were the original ZIPs and pinned public data. Rebuild exact membership, regrade all 1,878 archived generations, compare reference strings and reproduce tokenizer lengths. Success means no unexplained score or ID drift. Verified on CPU. Keep historical code read-only.

### P0 • Finish Notebook 13  /  pending artifact

If already running, let it finish. Otherwise run the frozen notebook once with the full Notebook 07 training ZIP. Budget roughly 45–90 minutes of T4 time plus setup for 1,122 generations. Actual time depends on Kaggle. Require 497 aligned pairs and 64 reversals per arm. Reject partial reports. Do not tune against these rows.

### P0 • Verify and interpret  /  CPU, 30–60 minutes

Run the heldout CLI on that archive. Check strict difference, paired interval, exact test, token ratio, accepted risk, multi-tool subset and order flips. Report the result even if worse. An interval spanning zero supports neither superiority nor equality. No retrospective noninferiority margin.

### P0 • Package and run  /  mostly implemented

A clean Python environment, the UI and CPU model path were exercised. Budget 30–60 minutes with Docker Engine for build, health, validation and disabled-model behavior. Run remote CI only after publication is authorized. Release as a local research demo with limitations until deployment checks pass.

### P1 • Evaluate the optional fallback  /  implemented on development

The held-out verifier also computes a secondary replay from already generated pairs. No additional GPU calls. Compare extra correct answers, extra wrong previews, abstentions and both token directions. For live use require an independent cost-weighted decision and measured tail latency. Do not choose a policy using test feedback.

> Freeze rule • The original base and step 375 comparison remains primary. A checkpoint or policy chosen after seeing test results needs a new evaluation set. Never combine the 96 selection cases with the 402 other development cases to inflate evidence.

## What would justify more work?

Prioritize outcomes on new inputs. These are prospective targets, not achieved results. Do not expand the product until its narrow workflow has a user and a measurable failure cost.

### P1 • Validate the problem  /  1–2 days, low compute

Interview three potential integrators. Collect at least 50 consented, redacted examples across normal requests, missing inputs, ambiguous IDs and irrelevant tools. Record the correct outcome, failure severity and current handling time. Stop commercialization claims if users prefer a form or a simple parser.

### P1 • Build an independent challenge set  /  1–3 days

Separate schema families and authors from tuning. Write a deterministic extractor for the same narrow use case. Include at least 100 fresh cases with two reviewers for ambiguous labels. Record agreement and adjudicate disagreements. Score task result, wrong-record previews, false refusals and time. Treat zero severe errors as a release gate for that fixture, not a safety guarantee.

### P1 • Compare only plausible alternatives  /  2–5 GPU hours

On new development examples compare native Qwen tool formatting and custom JSON. Add the deterministic baseline. Swap tool order, vary units and remove required facts. Pair identical requests and use disjoint author groups. Test a schema decoder only if structural failures remain material. Record first-token time, p50, p95 and accepted errors per 100 requests.

### P2 • Retrain only after a diagnosis  /  1–3 days

If missing-value behavior dominates, curate clarification and no-call examples. Preserve raw labels and a change log. Compare three seeds with identical budgets, split checks and the same benchmark. Budget at least three T4 training loops plus evaluation. Keep the simpler solution unless the added value survives fresh comparisons.

### P2 • Scale only with a real requirement

If concurrency matters, benchmark one warm worker against a bounded queue, then consider batching. Define a latency budget with users. Track rejections, queue depth and memory without storing raw prompts. Build a persistent database only when an explicit state or audit requirement warrants one.

> Avoid now • Agent orchestration, a larger base model, speculative reinforcement learning and a public endpoint would add cost while leaving the main uncertainties unresolved.

## How to present the project

Use the first two bullets for ML roles and the last two for applied AI roles. Replace development numbers only after the locked test has been verified. Keep qualifiers attached to each metric.

| Emphasis | Defensible resume wording |
| --- | --- |
| Training | Fine-tuned Qwen3-1.7B on 3,917 ToolACE examples using 3.21M trainable LoRA parameters on one T4. |
| Efficiency | Reduced output tokens by 29.8% with step-375 LoRA on 402 development queries, scoring 61.7% vs 59.5% exact match. |
| Evaluation | Built a paired tool-call evaluation pipeline with component bootstrap intervals, schema checks and error analysis. |
| Engineering | Built a FastAPI sandbox for typed order lookups and tested ID checks on 24 local model generations. |

### 30-second pitch

I wanted to know whether a small model could propose reliable API calls more efficiently. I trained LoRA adapters, compared them with a strong prompted base, and separated exact matches from schema validity. The selected checkpoint used about 30% fewer output tokens. Accuracy was inconclusive. I then built a local order demo where a valid call could fetch the wrong record, and added an explicit ID check.

### Two-minute walkthrough

Start with one incorrect but well-formed order lookup. Explain the 11,300-to-4,975 filter and connected split. Show why fixing the output protocol beat a naive prompt. Explain the rank-16 update and assistant-only loss. Present the 33 wins, 24 losses and uncertainty. Demonstrate the retry cost and the ID check. Finish with one limitation and the test needed to resolve it.

### Statements to avoid

Do not say “30% cheaper,” “statistically proven accuracy gain,” “95% correct API execution,” “zero hallucinations” or “deployed to production.” The current metrics describe proposed calls under a specific interface. Neither a high tool match nor a schema pass establishes downstream correctness.

> Trace each claim • Training archive and results/development.json for the first bullet. Confirmation and results/format.json for efficiency. toolforge/metrics.py for uncertainty. results/sandbox.json and tests/test_api.py for the demo.

## Questions an interviewer should ask

Use the code paths to demonstrate your answer. Acknowledge where a design choice came from convenience or a constraint rather than a controlled comparison.

### Why use LoRA if a prompt got most of the gain?

Prompting fixed trailing output. LoRA reduced generated length even for the same canonical answer. On the pilot it tied the base. A cheaper deterministic or native-template approach is still a serious competitor.

### What prevents leakage?

Connected grouping keeps normalized queries and tool families together. The script verifies group disjointness and frozen IDs. It cannot rule out similar schemas under new names or pretraining overlap.

### Why not just use JSON Schema?

It can check keys and types. A valid timestamp may be for the wrong day. A valid order ID may identify somebody else. Authorization and grounding require independent context.

### Why report both a p-value and an interval?

McNemar uses disagreement counts for paired binary outcomes. The grouped interval expresses plausible effect size under component resampling. Neither addresses all training and deployment uncertainty.

### Why not call 65.96% the new accuracy?

That is 248 divided by 376 accepted calls. With 26 rejections counted as failures, unconditional accuracy is still 248 divided by 402.

### Is the retry policy free?

No. The replay adds 26 base calls, increasing input length across the run. It delivers 11 extra matches but 14 new wrong calls. Abstaining can be preferable when a wrong call is expensive.

### How would you debug a sudden regression?

Verify revision, template, adapter hashes, token budget and input IDs. Compare invalid JSON, tool choice, keys and values separately. Inspect paired changes and request mix before starting training.

### What would make you stop using an LLM?

If a deterministic extractor covers the workflow at lower cost with fewer severe errors, use it. Keep the model only where language variation creates measurable value.

> The question to leave with the interviewer • When a tool call is valid but its effect is wrong, what evidence should the system require before acting?

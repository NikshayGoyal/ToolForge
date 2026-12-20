# ToolForge

**What changes when a small model learns to write a single tool call?** This project separates formatting, tool choice, argument fidelity and the result a user actually sees. It includes a reproducible ToolACE experiment, a CPU evaluator and a local FastAPI sandbox.

[![CPU checks on main](https://github.com/NikshayGoyal/ToolForge/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/NikshayGoyal/ToolForge/actions/workflows/test.yml)

**302 → 324 exact calls out of 497** with Qwen3-1.7B and rank-16 LoRA. The adapter emitted **28.8% fewer output tokens** under the same prompt and decoding rules. Seventeen of the 22 net gains came from requests with just one available tool. Malformed proposals rose from 13 to 25.

[Held-out results](docs/HELDOUT.md) · [Final audit](docs/FINAL_AUDIT.md) · [Reproduction levels](docs/REPRODUCE.md)

**Public quick check** · Run `python -m toolforge.check_results` with Python 3.12 and no model. This recomputes summaries from saved grades. The optional raw regrade requires private archives. The local inspector uses synthetic records and never calls an external API.

![Order lookup inspector with separate syntax, argument and order ID checks](docs/inspector.png)

## Run without a model

From the extracted repository root, use Python 3.12. The aggregate check uses only the standard library.

```powershell
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m toolforge.check_results
& $py -m pip install -r requirements.txt
& $py -m unittest discover -s tests -v
& $py -m uvicorn toolforge.api:app --host 127.0.0.1 --port 8000
```

Open [the inspector](http://127.0.0.1:8000/) or [API documentation](http://127.0.0.1:8000/docs). On macOS/Linux use `python3.12 -m venv .venv` and `.venv/bin/python` instead of the Windows interpreter. For a validator-only container, build with `docker build -t toolforge .` and run `docker run --rm -p 127.0.0.1:8000:8000 toolforge`. The Linux/amd64 validator image passed the Docker Desktop build, health and HTTP checks on Windows. The private CPU demo separately ran Qwen3-1.7B Q8_0 with the step-375 adapter. [Original release CI](https://github.com/NikshayGoyal/ToolForge/actions/runs/50643783717) passed the Docker-required job.

Try **Wrong value**, then **Wrong intent**. The first call uses a real ID from the wrong order and gets blocked. The second can pass every check and still answer the wrong question. That difference is central to this project.

## Final evaluation • 497 held-out ToolACE requests

| System | Strict hits | Output tokens | Median / p95 generation, ms |
|---|---:|---:|---:|
| Qwen3-1.7B | 302 (60.76%) | 35,876 | 2,059 / 7,887 |
| LoRA step 375 | 324 (65.19%) | 25,542 | 1,819 / 6,560 |

**+4.43 percentage points** (95% paired component bootstrap interval +0.82 to +7.99 pp) in strict single-call exact match with **28.8% fewer output tokens**. Most additional hits came from single-tool cases. Total input plus output fell 4.41%. Generation p99 rose from 10.40 to 12.62 seconds in this fixed-order T4 run. The adapter still made 139 argument errors and 25 malformed outputs. No API actions were executed. [Test analysis](docs/HELDOUT.md) · [Results](results/heldout.json) · [Text-free pairs](results/heldout-pairs.json)

Run `python -m toolforge.check_results` to recompute both development and held-out summaries. The published test set is spent. Use independent data for future model selection.

## Results on 402 development requests

The 96-example pilot chose the checkpoint. These 402 other requests compared the frozen base and adapter. Later explorations reused them. The primary metric is canonical JSON exact match including the tool name and arguments.

| Configuration | Strict hits | Output tokens | Input tokens | Median / p95 generation |
|---|---:|---:|---:|---:|
| Qwen3-1.7B with compact prompt and JSON stopping | 239 (59.45%) | 25,970 | 158,091 | 1,976 / 6,445 ms |
| Same setup with LoRA step 375 | 248 (61.69%) | 18,228 | 158,091 | 1,776 / 5,084 ms |
| Exploratory adapter → base retry | 259 (64.43%) | 20,876 | 171,327 | Offline replay only |

- The adapter fixed 33 cases and regressed on 24. The +2.24 percentage point difference remains uncertain (paired exact McNemar p = 0.289, component bootstrap interval −1.33 to +5.91 pp).
- **29.81% fewer output tokens** corresponds to 4.21% fewer input-plus-output tokens. On 262 pairs with identical canonical JSON, output length fell from 13,623 to 9,828 tokens. The strongest evidence is for more concise serialization.
- The original validator accepted 376 adapter proposals. Only 248 matched the target. Coverage, accepted accuracy and unconditional accuracy are different quantities.
- The optional retry used the base prediction on 26 rejected proposals, recovering 11 matches, admitting 14 additional mismatches and leaving one rejection. It used 4.42% more total tokens than the base. It has no measured live latency advantage. This exploratory policy is off by default.
- The benchmark measures one proposed call per eligible request. The independent two-tool sandbox demonstrates lookup outcomes with synthetic records. Neither demonstrates readiness for autonomous external actions.

## How it works

1. Verify the ToolACE file hash. Parse the first user and assistant messages, keep one-call labels with known tools and keys, deduplicate, and group connected rows by normalized question or tool prefix.
2. Benchmark an unchanged Qwen model with a compact response instruction and JSON-aware stopping. Disable thinking. Use greedy decoding, batch size one and a 256-token cap.
3. Adapt attention query and value projections with rank-16 LoRA. Train on the assistant JSON and EOS. The full run covered 3,917 examples. The selected snapshot saw 3,000.
4. Rebuild the original targets, verify sample IDs, regrade predictions, and resample connected groups. Compare typed validation and optional fallback without moving the primary metric.
5. Restrict the demo to two synthetic read-only lookups. Require one explicit matching order identifier before displaying a result. These domain checks are separate from the research score.

## Optional private inference

The repository does not distribute the selected weights. This path is for holders of the original private Notebook 07 ZIP. New training produces a separate experiment. The pinned adapter files are verified before loading. If using the separate evidence bundle, follow [the extraction steps](docs/REPRODUCE.md) and point TOOLFORGE_ARCHIVE at the extracted training ZIP instead of Downloads. In a new terminal at repository root:

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements-model.txt
$env:TOOLFORGE_ARCHIVE = "$HOME\Downloads\ToolForge-07-LoRA.zip"
& $py -m uvicorn toolforge.api:app --host 127.0.0.1 --port 8000 --workers 1
```

The first run downloads the pinned Qwen weights (about 4 GB). CPU uses BF16, CUDA uses FP16. For a verified local copy set TOOLFORGE_MODEL_DIR to its directory. Local overrides are trusted and should contain the pinned model. Free RAM, disk and dtype support matter. Check /health for model availability. To replay the 12 authored cases per model, stop the service and run `python -m toolforge.smoke` in that same environment. Keep a single worker to avoid model duplication. Do not expose this local demo on a public interface.

| Method | Route | Behavior |
|---|---|---|
| GET | /health, /catalog | Readiness and synthetic examples |
| POST | /validate | Supply query and text (a JSON string). Returns gate, nested issues, ID decision and local preview |
| POST | /predict | Supply query and optional retry boolean. Returns model output and checks. 503 if disabled, 429 if busy |

## Evidence and reproduction

- [Experiment ledger](docs/EXPERIMENTS.md) maps each decision to its evidence.
- [Protocol and artifact guide](docs/REPRODUCE.md) covers training, the locked evaluation, and private archive replay.
- [Historical pre-test assessment](docs/REVIEW.md) covers the initial findings and literature. [Final audit](docs/FINAL_AUDIT.md) supersedes its provisional conclusions.
- [Development report](results/development.json), [text-free paired measurements](results/paired.json), [output analysis](results/format.json), [sandbox outcomes](results/sandbox.json).
- [Training](notebooks/07_training.ipynb), [development](notebooks/10_development.ipynb), [reserved evaluation](notebooks/13_heldout.ipynb). Use the exact released adapter for historical replay. New training runs have distinct artifact identities.

The repository excludes original data, prompts containing dataset content, model weights, raw predictions and private credentials. For upstream terms and citation, consult [ToolACE](https://huggingface.co/datasets/Team-ACE/ToolACE), [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B), and the sources in the technical assessment.

## Release checks

On Windows run `Check-Release.cmd` with Python 3.12 installed. This creates a separate virtual environment and runs scorecard replay and tests. When a Linux Docker engine is available it builds the validator-only image, tests its health and HTTP responses, and removes the test container. Missing Docker is marked PENDING. CI runs `python verify_release.py --require-docker` and fails if Docker cannot be tested. To test an already running private CPU demo, run `python verify_release.py --live-port 12345` with its actual browser port in the configured environment. The source tree does not contain that private model.

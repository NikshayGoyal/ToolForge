# Reproduction and evidence guide

The weights, signed-in environment, private records and exact historical archives are separate from the code. Run from the root with Python 3.12. Keep private files under the ignored private/ directory. Never commit the separate evidence bundle.

## Four levels of verification

1. **Measure again from counts.** Run `python -m toolforge.check_results`. It compares every stored summary field for the 402-pair and 497-pair runs to a recomputation of text-free records. This requires no data downloads. It checks row types, paired metadata, group separation and reversal membership but still trusts the recorded grades. Run `python -m toolforge.diagnostics` for the additional descriptive comparisons.
2. **Rebuild and regrade.** Use the following PowerShell commands with the saved private archives. They verify the dataset checksum, split membership, training order, adapter digest, logged training records, predicted grades, paired alignment and gate counts. The Windows paths assume both project ZIPs were saved in Downloads and that the source ZIP has already been extracted. Replace the path if needed.

```powershell
$py = ".\.venv\Scripts\python.exe"
Expand-Archive -LiteralPath "$HOME\Downloads\ToolForge-private-evidence.zip" -DestinationPath .\private
& $py -m toolforge.fetch
& $py -m toolforge.audit private/data.json private/archives | Set-Content -Encoding UTF8 private/rebuilt.json
& $py -m toolforge.prefix private/archives
$env:TOOLFORGE_ARCHIVE = (Resolve-Path .\private\archives\ToolForge-07-LoRA.zip).Path
```

Each historical archive must occur exactly once. If you want to run the model from this bundle, set TOOLFORGE_ARCHIVE to private/archives/ToolForge-07-LoRA.zip. The program reads fixed named members directly, without extracting arbitrary archive paths. The development replay covers 672 pilot predictions (7 × 96) and 1,206 later predictions (3 × 402). Pilot and later measurements use different prompts and selection protocols across arms. Never report 1,878 independent users or questions. Only the split hash and basic population counts concern the held-out partition at this stage.

3. **Reconstruct token counts.** Install the optional model requirements. With the pinned tokenizer files from [the Qwen snapshot](https://huggingface.co/Qwen/Qwen3-1.7B/tree/70d244cc86ccca08cf5af4e1e306ecf908b1ad5e), run:

```powershell
& $py -c "from huggingface_hub import snapshot_download; from toolforge.config import MODEL,PIN; snapshot_download(MODEL,revision=PIN,allow_patterns=['tokenizer.json','tokenizer_config.json'],local_dir='private/tok')"
& $py -m toolforge.token_audit private/data.json private/tok private/archives
& $py -m toolforge.format_audit private/tok private/archives/ToolForge-10-Confirmation.zip
```

The template is loaded from the explicitly provided directory. Use only the upstream revision above. The independent renderer checks prompt lengths, supervised JSON + EOS lengths and round trips, not byte equality of saved training tensors. The prefix analysis is diagnostic only. Runtime validation rejects trailing content.

4. **Repeat model experiments.** The cleaned standalone Kaggle notebooks retain the historical preprocessing and scorer, with outputs and automatic package removal removed. Use a private fresh GPU session, Internet enabled and the original full training ZIP as a private input for notebooks 10 and 13. The project uses cuda:0. No need for two GPUs. Do not re-run a completed test to choose a model. The historical test is complete. Reserve new evaluation data for any changed model.

## Reserved evaluation

The public repository contains text-free measurements. The original private evidence bundle covers steps 01–12. Notebook 13 is a **separate ZIP**. After step 2, holders of both artifacts can verify the complete original release in one CPU command. This checks archive digests and compares all regenerated public pair records and both reports to the committed files. It also prints lexical overlap and argument diagnostics. It does not regenerate model outputs or re-tokenize text.

```powershell
& $py -m toolforge.verify_evidence private/data.json private/archives "$HOME\Downloads\ToolForge-13-Heldout.zip"
if ($LASTEXITCODE -ne 0) { throw "Historical evidence mismatch" }
```

To inspect the held-out summary separately:

```powershell
& $py -m toolforge.audit private/data.json "$HOME\Downloads\ToolForge-13-Heldout.zip" --heldout | Set-Content -Encoding UTF8 private/heldout-report.json
if ($LASTEXITCODE -ne 0) { throw "Held-out verification failed" }
```

Check 497 unique original pairs and 64 multi-tool order reversals per arm. Incomplete archives are rejected. Inspect paired.delta_pp, paired.delta_ci_pp, paired.p_exact, raw totals, multi_True, coverage and order flips. Do not silently promote the secondary fallback or numeric diagnostic to a primary endpoint. A partial ZIP is useful for diagnosis only. Notebook 13 periodically writes partial results but has no automatic resume.

## Training and portability

- Data revision and hash, model revision, original prompt, split digest and adapter hashes are in toolforge/config.py. The model revision is PIN. REVISION refers to ToolACE.
- Original environment recorded in the training ZIP: Python 3.13.16, PyTorch 2.11.0+cu130, Transformers 5.20.2, PEFT 0.21.2, Accelerate 1.15.0, Hugging Face Hub 1.33.0. The first probe failed with torchao 0.10.0. No quantization is required. Use a fresh disposable environment without that optional package. If already installed there, remove it with %pip uninstall -y torchao and restart before loading Transformers. Do not change a shared environment.
- Notebook 07 creates new weights. Its 490 optimizer groups (489 with nonzero learning rate) ran in about 30 minutes excluding setup on the original T4. Saving PEFT adapters does not preserve optimizer, RNG, scaler or scheduler state. Kernels and dependency versions can change weights. A new run must have its own manifest, adapter digest and evaluation records. Do not relax hash checks to mix runs. To run a new experiment, verify the two files for snapshot 375 and update the 375 hash mapping in a separate copy of the evaluation notebook, then use development data only. Never overwrite the historical config.
- API-only and CPU inference Linux package snapshots are included as .lock files. The CPU snapshot needs the PyTorch CPU package index for torch==2.11.0+cpu. These describe working environments, not cross-platform hash locks. Start with requirements.txt for the no-model UI. The recorded CPU generation uses BF16 and does not reproduce CUDA timings. Qwen base weights are downloaded separately.
- For faster API startup in offline environments, point TOOLFORGE_MODEL_DIR to a verified pinned snapshot. No training archive means validator-only. The Docker image intentionally contains no inference dependencies or personal files. Build and test it before any deployment. The [original CI run](https://github.com/NikshayGoyal/ToolForge/actions/runs/50643783717) passed. Check the workflow for the commit being reviewed.
- Historical notebooks are portable snapshots with duplicated code. Shared CPU code is authoritative for audits. Do not fix old metrics by editing snapshots. For new changes, add tests, rerun the CPU comparison, record differences and version the contract.

## Privacy and boundaries

Use only trusted model files. Limit hosts to loopback. The sample has no access control, durable storage, request queue or live external tools. Request fields are bounded after JSON parsing, not at the transport layer. A public deployment needs authorization, a body limit, request quotas, resource limits and redacted instrumentation. Neither the validator nor an order identifier authorizes a real read. ToolACE data and predictions can contain sensitive-looking values. Keep the raw archive private.

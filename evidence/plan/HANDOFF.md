# Member 1 execution handoff — independent baseline QA

This package is designed by Member 4 and executed by Member 1. All 30 expected outcomes were frozen before independent live execution. Please return every outcome, including failures; do not fix production code, change prompts, tune generation, omit cases or retry a failed case in place.

Plan SHA-256: `fc29b43a843bc8b19faa66581d72015dd81c2b6d22f99e448271b940c9d10ca3` (UTF-8 plan bytes with CRLF normalized to LF). The runner embeds this checksum and refuses an edited plan.

## Prepare a separate baseline checkout

Start PowerShell in your existing repository clone with your **working Python 3.11 CUDA virtual environment activated**. Capture that interpreter before changing directories:

```powershell
$qaInterpreter = (Get-Command python -ErrorAction Stop).Source
& $qaInterpreter -c "import sys,torch; print(sys.executable); print(sys.version); print(torch.__version__); print(torch.cuda.is_available())"
git fetch origin --tags
git worktree add --detach ..\claimguard-independent-run baseline-v1
```

Expected: Python 3.11, PyTorch 2.8.0+cu128, CUDA True; new worktree HEAD d89e811. If a command fails, stop and report it. Do not reuse or delete an existing run checkout to hide earlier evidence.

Extract `claimguard-independent-qa-handoff.zip` into the new `claimguard-independent-run` directory. Its contents are only Member 4's assigned files. The package deliberately omits the student's CPU virtual environment, model weights and production files. Do not switch this checkout to the QA branch: the runner requires HEAD at the exact baseline commit.

## Verify before executing

```powershell
Set-Location ..\claimguard-independent-run
git rev-parse HEAD
& $qaInterpreter -m pip check
& $qaInterpreter tests/test_integration.py --validate-plan
```

The expected baseline is `d89e8116b6694c0d9fa6f7a5a9b7a703c0d3adc9`. Validation lists CG-T01 through CG-T30 without loading the model. Dependencies must match the pinned requirements. If Git is not on PATH, use its full executable path and supply that same path through the runner's `--git-executable` argument.

## Execute all cases once, in one process

```powershell
& $qaInterpreter tests/test_integration.py --run --operator "Member1"
$qaRunExitCode = $LASTEXITCODE
Write-Output "Runner exit code: $qaRunExitCode"
```

Use a more specific operator identifier if desired. No warm-up case is excluded: CG-T01 includes first-request loading if needed. The model is imported once and its unchanged cached loader is reused by the real agent. No function/model is patched or substituted. Guardrail refusals may naturally avoid LLM inference.

The runner verifies the exact baseline HEAD/tag and protected tracked files, Python 3.11, all nine direct pins and the CUDA 12.8 runtime. It requests CUDA using the documented environment variable and does not change backend code. It executes all 30 frozen inputs sequentially, preserving each response or exception before continuing. It has no artificial per-request timeout: if you must interrupt a hung run with Ctrl+C, return the interrupted run and its summary; do not replace it with a successful-looking rerun.

Exit 0 means the run completed and preliminary checks passed, not a final independent verdict. Exit 1 means all cases completed but one or more preliminary checks failed. Exit 2 means a setup/integrity/interruption problem; consult `run-summary.json`. Errors do not selectively exclude subsequent cases unless execution is interrupted or integrity fails.

Return the complete newly created `evidence/runs/<UTC-UUID>/` directory, including `execution.log`, all response/record files, environment, copied plan, run manifests and checksums. Do not edit these files. Final independent grading is Member 4's responsibility.

## UI evidence after the batch

Use the unchanged baseline app for UI repeats:

```powershell
$env:CLAIMGUARD_DEVICE = 'cuda'
& $qaInterpreter -m streamlit run app.py
```

Repeat the identical inputs for CG-T01, CG-T02, CG-T07, CG-T17 and CG-T21, plus any cases needing investigation. Show the actual assessment and relevant expanded trace in screenshots. Name them `CG-Txx-ui-repeat-input.png` and `CG-Txx-ui-repeat-result.png` (multiple result images if necessary). UI runs are new executions, so record their real returned values and latency separately. Never imply that a screenshot is of the earlier terminal invocation. No screenshots are generated or fabricated by this terminal runner.

## Return checklist

- All CG-T01–CG-T30 records, including failures; complete run folder and log.
- Run summary and environment showing exact commit, actual GPU and package versions.
- Frozen plan and runner checksums; protected-file integrity result.
- UI repeat screenshots and any separate UI response evidence, clearly labelled.
- Any execution problem or manual intervention disclosed. No production fix until Member 4 reviews a confirmed weakness and Member 1 approves a targeted change.

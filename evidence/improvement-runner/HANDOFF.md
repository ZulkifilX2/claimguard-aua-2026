# Member 1 — versioned independent improved retest v1

Approved implementation target: **`3f498f4dfe89103e778aa00e9b3e885ac4805ac4`**. Frozen baseline: **`d89e8116b6694c0d9fa6f7a5a9b7a703c0d3adc9`**. These instructions preserve baseline evidence and do not modify production files. The implementation review is in `evidence/improvement-review/implementation-review.md`.

## Preparation

Start PowerShell in your existing repository clone with the **same working Python 3.11 CUDA virtual environment used for the completed baseline batch activated**. Use its interpreter, not an unrelated base Python (the earlier baseline preflight could not find torch metadata).

```powershell
$qaInterpreter = (Get-Command python -ErrorAction Stop).Source
& $qaInterpreter -c "import sys,torch; print(sys.executable); print(sys.version); print(torch.__version__); print('CUDA:',torch.cuda.is_available()); assert sys.version_info[:2] == (3,11); assert torch.cuda.is_available()"
git fetch origin --tags
git worktree add --detach ..\claimguard-improved-retest-v1 3f498f4dfe89103e778aa00e9b3e885ac4805ac4
```

Stop if any command fails. If the destination already exists, report it rather than deleting prior work/evidence. Keep the original baseline worktree and run folders untouched.

Extract `claimguard-improved-retest-v1-handoff.zip` into the new `claimguard-improved-retest-v1` worktree. The archive includes QA files and frozen grader/plans only, with no production code, virtual environment or weights. **Do not switch this run checkout to the independent-qa branch:** HEAD must stay at the exact improved commit. The original baseline runner is included as a verified grading library; do not execute its baseline-only `--run` command on improved source.

## Verify exact target, dependencies and frozen schedule

```powershell
Set-Location ..\claimguard-improved-retest-v1
git rev-parse HEAD
& $qaInterpreter -m pip check
& $qaInterpreter evidence/improvement-runner/retest_v1.py --validate-plan
& $qaInterpreter evidence/improvement-runner/retest_v1.py --self-check
```

Expected target: `3f498f4dfe89103e778aa00e9b3e885ac4805ac4`. Validation reports **50 calls = 2 identical + 30 original + 18 focused**, with 48 distinct IDs. Offline self-check reports 12 checks. Neither command loads the agent/model. The runner verifies normalized-LF hashes for both frozen plans, original grader and schedule.

Run the production automated suite explicitly (the included QA grading module has its own six offline checks, so running all files in `tests/` after extraction would add those to the count):

```powershell
& $qaInterpreter -m pytest tests/test_agent.py tests/test_tools.py tests/test_guardrails.py -q 2>&1 | Tee-Object -FilePath evidence/improvement-review/member1-target-automated-tests.txt
```

Expected: 205 passing production tests. Return the actual output even if it differs. Keep this controlled-output suite separate from live inference evidence. Wait for pytest to finish; the live runner starts a new process and uses no test fixtures.

## Execute the complete live retest

```powershell
& $qaInterpreter evidence/improvement-runner/retest_v1.py --run --operator "Member1"
$qaRetestExitCode = $LASTEXITCODE
Write-Output "Retest runner exit code: $qaRetestExitCode"
```

If Git is unavailable on PATH, provide its full executable path using `--git-executable 'C:\path\to\git.exe'`. Use a more specific operator identifier if desired.

The runner requires HEAD at the exact improved commit, original baseline tag, unchanged reviewed source, pinned direct packages, CUDA availability/runtime 12.8 and the configured Qwen model/revision. No CPU, fixture or fabricated-response fallback exists. All 50 requests run sequentially in this one process using the unchanged model cache. There are no automatic retries or selectively omitted failing cases. Do not warm up with an unrecorded request or alter any expectation.

Evidence is created in a new unique folder:

```text
evidence/improved-runs/target-3f498f4/<UTC-UUID>/
  identical-retests/CG-T25-response.json and CG-T25-record.json
  identical-retests/CG-T26-response.json and CG-T26-record.json
  original-30/CG-T01...CG-T30 response and record files
  focused-18/CG-R01...CG-R18 response and record files
  environment.json
  original-frozen-plan.json
  focused-frozen-plan.json
  frozen-schedule.json
  run-start.json
  run-summary.json
  execution.log
  SHA256SUMS.txt
```

The response files preserve actual return values. Records store exact input/expectation, actual status/decision/answer/latency and trace observations. Requested, explicitly rejected and uncertain execution stages are distinguished without inventing telemetry. Invalid/non-JSON responses and exceptions are retained honestly. Every final independent verdict remains PENDING for Member 4 review.

Exit 0: complete run and all preliminary checks passed. Exit 1: complete run with one or more preliminary failures. Exit 2: setup/integrity/interruption problem. Always return the complete evidence directory, including failed preflights, failed cases and logs; do not edit files. No artificial request timeout is imposed. If you interrupt a hung run, disclose it and return partial evidence before discussing a new run.

The original-30 suite is the only before/after 30-case score comparison. The explicit identical pair repeats are planned validations, not retries; their separate folders prevent overwriting the later original-suite T25/T26 runs. First-request loading belongs to the initial pair; original-suite T01 is warm in this schedule, so no speed-improvement claim may be inferred from that difference.

## Return and UI evidence

Return the **entire** new improved-run folder, the actual production automated-test output and any execution issues. Member 4 independently grades the results. No 30/30, 18/18 or improvement percentage is claimed in advance.

After the batch, separately repeat the two identical failure inputs in the improved Streamlit app with `CLAIMGUARD_DEVICE=cuda`. Capture the exact input, assessment, proposed arguments and actual result/trace, plus improved checkout provenance. Name these clearly as `CG-T25-improved-ui-repeat-*` / `CG-T26-improved-ui-repeat-*`. Preserve their own actual latencies; do not substitute them for terminal timings. These screenshots are additional executions and must not replace baseline images.

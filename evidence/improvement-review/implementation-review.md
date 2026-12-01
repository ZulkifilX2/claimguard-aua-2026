# Review of the approved validator improvement

Target: `3f498f4dfe89103e778aa00e9b3e885ac4805ac4`, branch `feature/validator-improvement`. Baseline: `d89e8116b6694c0d9fa6f7a5a9b7a703c0d3adc9`. Verdict: **within the approved scope and ready for independent live retesting**. This is not a claim that improved live behavior has passed.

## Source and automated verification

- The exact baseline-to-target diff modifies only `agent.py` and `tests/test_agent.py`: 89 insertions, 2 deletions.
- Whole-word `cab`/`cabs` aliases were added to the existing proposal-consistency vocabulary. The existing word-boundary matcher is unchanged, so this does not become keyword tool routing or intentionally match cable/cabinet.
- A narrow `Receipt reference:` regular expression recognizes only a standalone, explicitly labelled bare unsigned integer at the beginning of input or after a period/semicolon and before a permitted clause boundary/end. Decimal, signed, currency-qualified and unresolved numeric fields are retained. Only numeric-grounding text is filtered; category checks, request guardrails and foreign-currency checks still inspect the complete input.
- Numeric candidates must still equal the singleton proposed amount. The code does not select the first number, reduce grounding to number membership or bypass validation. Existing backend type/range/precision/currency checks and tool allowlists are unchanged.
- No model, prompt, tools, policy data, guardrail, UI, requirements, shared contract or public function signature changed.
- Independently reran the pinned source's automated tests in a separate detached checkout on the student's Python 3.11.9 CPU environment: **205 passed in 0.84 seconds**. This includes the original 176 tests and 29 appended owner-authored regression cases. Member 1 reported 0.60 seconds on their machine; that is a separate run, not substituted for this measured rerun.
- All nine tracked Python files passed in-memory `compile()` checks. The reviewed checkout is clean; the baseline tag remains unchanged. Metadata and source byte hashes: `implementation-review.json`.

The automated agent tests use controlled model proposals to exercise the real validator/tools; they are not independent improved live-model results. Narrow metadata recognition still has format/language limits; no general natural-language parser or receipt verification is claimed.

## Versioned retest runner v1

New file: `evidence/improvement-runner/retest_v1.py`, normalized SHA-256 `19a22f537a000f60cf1b4c8d45d9ee02050fe5da9a2be575fced95c19ae5b780`. Original `tests/test_integration.py`, both frozen case plans, baseline evidence and original judgments remain unchanged.

The runner pins HEAD to the exact improved commit, verifies that only the approved two files differ from the baseline, verifies protected tracked source before/after the run, enforces Python 3.11, all nine direct pins, CUDA 12.8 and unchanged model revision, and verifies both frozen plans, the frozen original grader and the fixed execution schedule.

It uses the actual agent in one fresh process for **50 planned calls**:

1. `identical-retests/CG-T25` and `identical-retests/CG-T26`: exact original failure inputs and expectations, 2 calls.
2. `original-30/CG-T01` through `CG-T30`: all 30 original cases in original order, 30 calls.
3. `focused-18/CG-R01` through `CG-R18`: all 18 frozen focused cases, 18 calls.

There are 48 distinct IDs; the two repeated failure IDs are planned scored retests in separate suite directories, not automatic retries. The before/after percentage comparison uses the **original-30 suite only** (baseline 28/30 versus the eventual independently graded improved result). Other suites remain separate; do not inflate the comparison denominator to 50 or claim any improved percentage before results arrive.

The first identical retest includes model loading if needed. Original-suite CG-T01 is later in the process, so its warm timing is not directly comparable to the original baseline's first-request timing. All reported latencies and separate runner wall times are saved; no processing stages or durations are simulated.

No model, tool, validator or return value is patched/substituted. Every call is attempted in the frozen schedule, even after failed preliminary checks; actual responses/exceptions are saved before moving on. No subset/retry option or CPU fallback is provided. Final independent verdicts remain PENDING. An interrupt preserves partial evidence and lists unstarted calls.

Twelve offline grader/schedule checks passed without importing agent/model/torch. These are runner checks, not twelve live-case passes. Full improved live inference is still pending on Member 1's working NVIDIA environment.

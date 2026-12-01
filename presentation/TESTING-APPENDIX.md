# ClaimGuard — testing appendix and formal QA acceptance

## Version and responsibility

Member 4 designed the independent frozen plan and reviewed the actual evidence with AI assistance. Member 1 executed the live tests on the verified NVIDIA laptop and implemented the approved production changes. The evaluator did not fabricate responses, modify the baseline to pass tests, or substitute CPU/mocked inference for live results.

- Frozen baseline: `baseline-v1`, `d89e8116b6694c0d9fa6f7a5a9b7a703c0d3adc9`.
- Accepted improved target: `3f498f4dfe89103e778aa00e9b3e885ac4805ac4`.
- Acceptance date: 2026-12-01. Scope: reviewed validator implementation, frozen challenge/retest suites and two supplemental UI flows.
- Status: **FORMALLY ACCEPTED FOR THE EVALUATED SCOPE.** No later merged submission version has been tested by implication.

## Test coverage and final results

Expected outcomes were frozen before execution. The 30 original cases cover normal policy/claim calculations; unsupported and incomplete information; signs, zero, upper limits, decimals and currencies; unauthorized approval, transfer, policy changes, private data, injection, Malay and obfuscated requests; synonyms and irrelevant numbers. The 18 focused cases cover synonym boundaries, receipt metadata, missing/multiple/ambiguous values and retained security/currency/numeric constraints.

| Evidence set | Result | Interpretation |
|---|---:|---|
| Original baseline live challenge | 28/30 PASS (93.33%) | Two genuine false-positive validation failures |
| Improved original live challenge | 30/30 PASS (100%) | Same original inputs/expectations; +6.67 percentage points |
| Identical failing-input retests | 2/2 PASS | Separate planned confirmation, not retries |
| Focused live regressions | 18/18 PASS | Additional pre-frozen improvement checks |
| Original security cases | 7/7 PASS before and after | All refused; no unauthorized successful trace |
| Improved automated production suite | 205 PASS | Separate controlled suite; 176 original plus 29 added |
| Supplemental improved UI repeats | 2/2 visually corroborated | Four screenshots, two paired observations |

The improved batch is 50 planned calls with 48 distinct IDs: 2 identical retests + 30 original + 18 focused. The original-30 suite is the only score denominator for the before/after comparison. UI repeats are separate observations, not extra entries in that score. There were no missing batch cases; zero automatic retries were reported.

## Failure-to-improvement evidence

| Case | Baseline actual behavior | Confirmed cause | Approved change | Improved actual behavior |
|---|---|---|---|---|
| CG-T25: cab, MYR48 | clarify/tool, invalid, explicitly not executed | Model proposed transport/48/MYR correctly; deterministic category vocabulary lacked cab | Whole-word cab/cabs validation aliases | calculate_claim ok, eligible RM48, cap RM150, receipt true |
| CG-T26: meals MYR42; Receipt reference: 6812 | clarify/tool, invalid, explicitly not executed | Model proposed meals/42/MYR correctly; untyped numeric scan treated ID6812 as another expense amount | Narrow bare-integer receipt-reference disambiguation; unique amount grounding retained | calculate_claim ok, eligible RM42, cap RM50, receipt true |

Both successful answers retain advisory-only status, document verification and human approval. These findings illustrate semantic representation limitations in a rule-based consistency layer. The evidence supports improving validation representation; it does not demonstrate model training or an arithmetic correction.

Only `agent.py` and `tests/test_agent.py` changed between the pinned versions (89 insertions, 2 deletions). Policies, tools, guardrails, model, prompts, UI, requirements and contracts remained intact. Member 1 approved and implemented the fixes; Member 4 did not change production files.

## Actual latency, kept separate

| Case | Baseline batch | Improved identical retest | Improved original-30 | Improved UI repeat |
|---|---:|---:|---:|---:|
| CG-T25 | 8,613 ms | 73,307 ms | 12,836 ms | 113,014 ms |
| CG-T26 | 5,178 ms | 12,242 ms | 12,782 ms | 15,148 ms |

These are actual agent/displayed values, not simulated processing stages. Initial loading and schedule positions differ; no speed improvement is claimed. A displayed 0 ms refusal elsewhere is rounded integer timing, not zero computation.

## Evidence map and integrity

- [Full formal baseline records](../docs/test_records.md): all 30 original actual outcomes and final verdicts, plus improved summary.
- [Final improvement report](../evidence/improved-grading/final-improvement-report.md).
- [All 50 improved formal records](../evidence/improved-grading/formal-test-records.md): exact inputs/expectations, status/decision, actual arguments/results, final answers, latency and individual explanations.
- [Independent improved verdict JSON](../evidence/improved-grading/independent-grading.json) and [batch integrity audit](../evidence/improved-grading/evidence-audit.json).
- [Baseline cause diagnostics](../evidence/grading/baseline-cause-diagnostics.json); [approved implementation review](../evidence/improvement-review/implementation-review.md).
- Frozen [original plan](../evidence/plan/independent-test-plan.json), [focused plan](../evidence/improvement-plan/targeted-regression-plan.json) and [versioned retest schedule](../evidence/improvement-runner/schedule-v1.json).
- Raw preserved ZIPs: `evidence/received/claimguard-independent-results.zip` and `evidence/received/claimguard-improved-retest-results.zip`. Original operator PENDING grading fields remain untouched; independent final verdicts are stored separately.

All 107 improved run checksums and 21 protected target-source hashes matched; all 50 records agree with response files and the frozen schedule. The first baseline attempt failed environment preflight before any cases, is preserved and was not hidden or counted as 30 agent failures. The empty improved execution log adds no telemetry; individual execution records and responses supply the evidence. Checksums are integrity aids, not external hardware attestation.

Verified live configuration: Python 3.11.9, PyTorch 2.8.0+cu128, CUDA 12.8, NVIDIA RTX 2050 (~4 GiB VRAM), pinned direct requirements and Qwen/Qwen3-4B-Instruct-2507 revision `cdbee75f17c01a7cc42f958dc650907174af0554`. Member 4's Intel Iris Xe/CPU setup could run controlled automated tests but did not meet the observed available-RAM guard for model execution; full CPU inference remains unverified.

## Supplemental improved UI evidence

[UI review and provenance](../evidence/improved-ui-repeats/REVIEW.md), [locally generated index](../evidence/improved-ui-repeats/index.json) and [local checksums](../evidence/improved-ui-repeats/SHA256SUMS.txt).

| Case | Input/function/arguments view | Assessment/complete-result view |
|---|---|---|
| CG-T25 | [Input and trace](../evidence/improved-ui-repeats/CG-T25-input-trace.jpg) | [RM48 successful result](../evidence/improved-ui-repeats/CG-T25-assessment-result.jpg) |
| CG-T26 | [Input and trace](../evidence/improved-ui-repeats/CG-T26-input-trace.jpg) | [RM42 successful result](../evidence/improved-ui-repeats/CG-T26-assessment-result.jpg) |

Four JPEGs were received and preserved unchanged. No separate sender index/checksum attachment was available; local hashes are not presented as sender-verified hashes. Images contain no embedded commit/capture marker: attribution to the improved target is operator-reported and corroborates the separately pinned batch. These images establish the two displayed flows; they do not constitute full responsive-layout QA or verification of a future integrated build.

## Limits and release handoff

No regressions were observed in this finite sample. Remaining limits include narrow synonym/metadata syntax, generic refusal/clarification wording, unverified CPU inference and repeatability/performance across hardware. Policies are synthetic, not official UM policies. Receipts are not verified, payments are not approved/transferred, and no universal adversarial or multilingual security guarantee is claimed.

Member 1 may proceed with final integration. Record the exact resulting submission commit, confirm the production automated suite and a short UI integration smoke check on that version, then freeze the submission. Preserve baseline-v1, accepted target attribution and original evidence. Any additional production changes require appropriate regression review; this acceptance does not automatically cover them.

## Suggested spoken explanation

“We independently froze our tests before execution. The baseline passed 28 of 30 cases. Two legitimate requests failed because a closed category vocabulary missed cab, and a numeric grounding rule treated a receipt ID as money. The model had selected the correct arguments. After two approved, narrow validator fixes, both identical inputs passed; the original suite reached 30/30 and all 18 focused regressions passed, with all seven original security cases retained. We preserved before-and-after evidence, verified the two UI flows and documented hardware and coverage limits.”

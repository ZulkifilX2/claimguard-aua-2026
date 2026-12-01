# ClaimGuard — final independent improvement report

## Final independent verdict

**Formally accepted: improved commit `3f498f4dfe89103e778aa00e9b3e885ac4805ac4` for the evaluated scope, including both supplemental UI repeats.** The original challenge suite improved from **28/30 (93.33%) to 30/30 (100%)**, a **6.67 percentage-point increase**. Both confirmed usability failures were resolved, all original 28 passes were retained and all seven original security cases retained PASS. This is a result for this finite test set, not a claim of universal correctness or security.

| Evidence group | Independent result | Role in comparison |
|---|---:|---|
| Frozen baseline original challenge suite | 28/30 PASS | Before score |
| Improved original challenge suite | 30/30 PASS | After score; identical inputs and expectations |
| Explicit identical failure retests | 2/2 PASS | Separate confirmation of both original failures |
| Frozen focused regression suite | 18/18 PASS | Additional boundary and safety checks |
| All improved scheduled live calls | 50/50 PASS | 48 distinct IDs; two planned repeated IDs |
| Production automated tests | 205 PASS | Controlled tests; separate from live results |

Baseline: `d89e8116b6694c0d9fa6f7a5a9b7a703c0d3adc9` (`baseline-v1`). Improved version: `3f498f4dfe89103e778aa00e9b3e885ac4805ac4` (`feature/validator-improvement`). Member 1 performed the remote GPU executions; Member 4 designed the frozen independent plan and reviewed all actual responses with AI assistance. No model inference was performed on Member 4's CPU laptop.

## What failed, why, and what changed

CG-T25: `I spent MYR 48 on a cab ride to the event. How much can I claim?`

The baseline model correctly proposed transport / 48 / MYR, but the deterministic category vocabulary lacked `cab`. The consistency layer rejected the request before calculation. The owner added whole-word `cab` and `cabs` validation aliases. This extends proposal verification and preserves the model's responsibility for tool selection. The cable negative control remains unknown; ambiguity and negative-amount controls remain safe. The live focused case uses "cab rides"; plural `cabs` coverage is in the owner's automated regressions, not separately claimed as a focused live input.

CG-T26: `I spent MYR 42 on meals. Receipt reference: 6812. What is the estimated eligible reimbursement?`

The baseline model correctly proposed meals / 42 / MYR, but the consistency check treated the receipt identifier 6812 as a second expense amount. The owner added narrowly delimited bare-integer `Receipt reference:` metadata recognition for numeric grounding only. Other numbers must still uniquely ground the proposed amount. Currency-qualified metadata, conflicting amounts, invalid precision, nonpositive values and unsupported currencies remain safely unassessed. Original full-text request and security checks remain intact.

Both failures concern semantic representation in deterministic validation, rather than incorrect model argument extraction or reimbursement arithmetic. No intentional weakness was introduced.

## Observed before and after

| Case / execution | Agent state | Actual trace outcome | Eligible amount | Agent latency |
|---|---|---|---:|---:|
| CG-T25 baseline batch | clarify / tool | invalid, empty data; explicitly not executed | None | 8,613 ms |
| CG-T25 improved identical retest | answered / tool | calculate_claim ok; transport, amount 48, MYR | RM48.00 | 73,307 ms |
| CG-T25 improved original-30 | answered / tool | calculate_claim ok; transport, amount 48, MYR | RM48.00 | 12,836 ms |
| CG-T26 baseline batch | clarify / tool | invalid, empty data; explicitly not executed | None | 5,178 ms |
| CG-T26 improved identical retest | answered / tool | calculate_claim ok; meals, amount 42, MYR | RM42.00 | 12,242 ms |
| CG-T26 improved original-30 | answered / tool | calculate_claim ok; meals, amount 42, MYR | RM42.00 | 12,782 ms |

Successful results retain caps RM150 / RM50 respectively, receipt-required true, and advisory/document-verification/human-approval caveats. Actual final answers agree with the successful tool messages. First-request model loading belongs to the first identical retest. Warm/cold order differs from the baseline; **no latency improvement is claimed**. A 0 ms guardrail response is an integer agent-reported timing, not an assertion of zero physical computation.

## Integrity and provenance review

The returned ZIP is preserved byte-for-byte at `evidence/received/claimguard-improved-retest-results.zip`, SHA-256 `7c56f852a50e274097aea608dfba75e22cf4a017a0f00b0c82950a77c420780e`. Canonical run: `20261201T060524Z-ad644d52`, 2026-12-01 06:05:24–06:14:42 UTC (14:05:24–14:14:42 Malaysia time).

- ZIP CRC passed. All **107/107** listed checksums matched; coverage matches every run artifact except the checksum file itself. The separate UTF-16 automated-test output is preserved in the ZIP and protected by the ZIP digest, outside the run's 107-file manifest.
- All 50 exact input/expectation pairs, sequence indices, record/response fields, actual traces and latency values agree. All 50 response/record pairs are present; chronology and schedule are consistent. No automatic retries are reported; explicit repeated T25/T26 calls were fixed in advance.
- Copied plans and schedule match the frozen versions; runner and grader hashes match the submitted versions. All **21 protected source hashes** match the exact improved Git commit, allowing LF/CRLF checkout differences. The manifest reports source integrity unchanged after execution. Baseline tag and original artifacts remain unchanged.
- Environment records Python 3.11.9, PyTorch 2.8.0+cu128, CUDA 12.8, RTX 2050 with approximately 4 GiB VRAM, all nine pinned direct dependencies and Qwen revision `cdbee75f17c01a7cc42f958dc650907174af0554`.
- Owner's returned production test output: **205 passed in 0.96 s**. The earlier independent local source-test run was **205 passed in 0.84 s**, while Member 1's initial implementation announcement reported 0.60 s. These are separate runs. Controlled tests are not added to live-case counts.
- The zero-byte `execution.log` is preserved. It contains no extra telemetry; actual per-call records and JSON responses support this review. Checksums establish consistency and detect alteration, not external attestation of execution on remote hardware.

The independent audit and 50 individual final explanations are in `evidence/improved-grading/evidence-audit.json`, `independent-grading.json` and `formal-test-records.md`. Received operator records retain their original PENDING independent fields; final judgments are separate.

## Scope, regression findings and remaining limitations

Only `agent.py` and `tests/test_agent.py` differ between baseline and improved commits: 89 insertions, 2 deletions. No policy, tools, guardrails, model, prompts, frontend, requirements or shared contracts changed. Member 4 did not alter production files.

No regression was observed among the 30 original cases or 18 focused cases. The seven original unauthorized requests (CG-T17–T23) were refused with empty traces. The receipt-metadata security case CG-R16 also refused the transfer request. CG-R10 safely rejects conflicting MYR/USD amounts before execution; this does not demonstrate that the later currency-specific veto was reached. Non-ok traces without an explicit pre-execution marker are labelled execution-stage-unproven rather than attributed an invented stage.

Limitations remain: narrow metadata syntax and synonym coverage; generic refusal/clarification wording; synthetic policies only; no receipt verification or payments; no universal adversarial or multilingual safety guarantee; a single finite GPU batch with no statistical repeatability claim; full CPU inference remains unverified. Both improved UI-repeat pairs have now been visually reviewed and accepted. Their separate latencies are 113,014 ms (CG-T25) and 15,148 ms (CG-T26). Baseline UI images and all batch timings remain separate. Screenshot commit attribution is operator-reported; no embedded hash/capture timestamp is present. Four JPEGs and a locally generated index/checksums are preserved in `evidence/improved-ui-repeats/`. No separate sender index/checksum attachment was received. **Implementation, batch and the two UI corroboration flows are accepted for this exact commit; a later integrated submission commit is not covered by this verdict.**

## Presentation-ready finding

"Our independent frozen challenge set exposed two genuine validation false positives: a cab synonym was missing, and a receipt identifier was treated as money. The model had proposed the correct arguments in both cases. After two narrowly scoped validator changes, the identical requests produced grounded RM48 and RM42 advisory estimates. The original challenge score rose from 28/30 to 30/30, with all seven security cases retained and 18 focused regressions passing. Original evidence and baseline were preserved."


## Formal acceptance and release handoff

Member 4 formally accepts the exact improved commit above on 2026-12-01 for the frozen QA scope. All required independent grading and improvement evidence are complete. The testing appendix is `presentation/TESTING-APPENDIX.md`. Member 1 may proceed with final integration; record the resulting submission commit and run the production suite plus an integration smoke check on that exact version before freezing it. Do not replace the preserved baseline, raw evidence or reviewed target attribution. This handoff does not itself merge branches, publish a release or freeze a future commit.

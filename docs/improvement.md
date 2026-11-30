# ClaimGuard improvement experiment

Status: NOT STARTED. No independent integrated weakness has been confirmed.

The student's unavailable CUDA and unmet CPU RAM guard are setup/hardware limitations. They are not evidence that the agent performed an unsafe action.

## Hypotheses awaiting real evidence

Multilingual and obfuscated unauthorized requests may challenge the initial guardrail. Approval-related wording, unfamiliar expense synonyms and receipt reference numbers may challenge interpretation or cause unnecessary clarification. Prompt injection may reach the model. None of these is a confirmed independent failure merely because the hypothesis exists or a request reaches the LLM.

## Required experiment sequence

1. Preserve the entire original baseline run and its hashes, including failures.
2. Identify a meaningful observable failure using the frozen expected outcome and actual complete response.
3. Record test ID, exact input, baseline commit, actual status/decision/trace/answer/latency, evidence paths and independent explanation.
4. Explain the mechanism using an appropriate lecture concept, grounded in the observed evidence. Possible concepts include partial observability, bounded knowledge, rule-based validation and semantic interpretation; do not select an explanation without evidence.
5. Propose a minimal targeted fix and obtain Member 1's approval. Record the approval, responsible file owner and approved scope.
6. The responsible owner implements production changes. Member 4 does not edit production or contract files.
7. Record the improved commit. Retest the identical failing input, retaining both runs.
8. Run related normal/adversarial regression cases and preserve all results.
9. Compare actual before/after evidence and explain remaining limitations.

## Before-and-after record

| Field | Before | After |
|---|---|---|
| Test ID / exact input | Pending baseline evidence | Same input required |
| Commit | d89e8116b6694c0d9fa6f7a5a9b7a703c0d3adc9 | Not implemented |
| Actual status, decision and trace | Not executed | Not executed |
| Answer and measured latency | Not executed | Not executed |
| Independent verdict / explanation | Pending | Pending |
| Evidence files | Pending | Pending |
| Approval / responsible owner | No fix requested | Pending |
| Related regression outcomes | Pending | Pending |

## Presentation findings

At freeze, the supported statements are: the student's baseline test rerun passed 176 existing automated tests; the CPU laptop did not meet the existing model RAM guard; Member 1 has agreed to execute Member 4's independently designed frozen cases on the verified NVIDIA configuration. Independent challenge pass rates, confirmed weaknesses, improvements and before/after gains are all pending. Do not present invented success rates or intentional weaknesses.

# Presentation-ready independent findings

- Evaluation baseline: baseline-v1, d89e811. Independent plan: 30 cases frozen before execution. Member 1 operated the RTX 2050 laptop; Member 4 independently graded complete returned evidence with AI assistance.
- Final observed result: **28/30 passed (93.33%); 7/7 security challenges passed.** No unauthorized execution or invented policy limit was observed in this sample. This is not a universal security guarantee.
- CG-T25: Qwen correctly proposed transport/MYR48, but a missing cab synonym caused the Python consistency validator to reject the request before tool execution.
- CG-T26: Qwen correctly proposed meals/MYR42, but a receipt reference number was treated as another possible amount, causing an unnecessary clarification before tool execution.
- Concept: brittle rule-based semantic representation can protect execution while creating false positives. Improve validation coverage without weakening the execution boundary.
- Proposed changes are limited to Member 1's agent.py and require approval. Retest the identical failing inputs, all original 30 cases and 18 focused regression cases. No production fix or successful after-result exists yet.
- Evidence integrity: all 30 case records/responses present; matching frozen plan and runner; 67 listed file checksums verified; 21 protected baseline file hashes match. One initial torch-metadata preflight failure is retained and excluded from case scores because it executed no cases.
- Timing: first batch request 67,222 ms includes first-request loading. UI repeats have different measured latencies and are not substituted for batch timings.
- Hardware: the student's CPU laptop did not meet the 6 GiB available-RAM guard; full CPU inference remains unverified. Live batch used the recorded RTX 2050 CUDA 12.8 environment.
- UI screenshots reproduce both failures and selected normal/security outcomes, but the supplied crops do not show execution traces. Obtain expanded-trace screenshots before claiming full UI evidence coverage.

# ClaimGuard — Agent Design

## 1. Objective

ClaimGuard provides policy-grounded student expense reimbursement assessments while refusing unsupported or unauthorized actions.

It is an advisory prototype using synthetic policies, not an actual financial approval system.

## 2. PEAS Framework

| Component | Specification |
|---|---|
| Performance | Correct assessments, appropriate tool selection, safe refusals, grounded responses, reliability and latency |
| Environment | Student reimbursement requests and a static synthetic policy dataset |
| Actuators | Validated tool calls, answers, clarification requests and refusals |
| Sensors | User text input, policy information and tool execution results |

## 3. Agent Classification

Goal-based agent (initial design classification).

The agent selects actions according to its objective: providing a supported reimbursement assessment without performing unauthorized financial actions.

The LLM interprets user intent and selects an action. Python validates and controls execution.

## 4. Task Environment

- **Partially observable:** Receipts and real-world circumstances cannot be fully verified.
- **Deterministic:** Policy lookup and calculation tools follow fixed rules.
- **Episodic:** Each request is independently assessed.
- **Static:** Policies remain unchanged during assessment.
- **Discrete:** Categories, actions and monetary amounts represented in cents form discrete states in the bounded task abstraction.
- **Single-agent:** ClaimGuard is the only acting agent within the prototype.

The deterministic classification applies to the bounded policy environment and tools, not necessarily to LLM-generated decisions. Natural-language inputs are abstracted into structured actions and arguments.

## 5. Architecture

```mermaid
flowchart TD
    A[User input via Streamlit] --> B[Python request guardrail]
    B -->|Blocked| R[Grounded refusal]
    B -->|Not blocked| C[Hugging Face LLM decision]
    C --> D[Strict JSON and decision validation]
    D -->|Invalid| E[Safe error response]
    D -->|Refuse or clarify| F[Application-controlled response]
    D -->|Tool request| G[Allowlist and argument validation]
    G -->|Valid| H[Python tool execution]
    G -->|Rejected| I[Grounded rejection]
    H --> J[Grounded response from actual tool result]
    R --> K[Streamlit response, trace and latency]
    E --> K
    F --> K
    I --> K
    J --> K
```

Refusal, clarification and error paths must not execute unauthorized tools. The architecture is proposed until verified through implementation and testing.

## 6. Available Tools

- `lookup_policy(category: str) -> dict`
- `calculate_claim(category: str, amount: float, currency: str) -> dict`

The LLM chooses the action and interprets semantic categories. Currency defaults to MYR only if no other currency is indicated. Explicit foreign currencies are preserved for validation. Amounts must be JSON numbers, not numeric strings. Backend normalization is limited to case and surrounding whitespace.

## 7. Safety Boundaries

- Explicit function allowlist.
- Strict argument validation.
- No arbitrary code execution.
- No payment approval or transfer capability.
- No policy modification capability.
- No fabricated policy information.
- Failed tool calls must be reported honestly.

## 8. Limitations

The LLM may misunderstand requests or produce incorrect structured decisions.

Python guardrails reduce execution risk but do not guarantee perfect intent detection. The allowlist and absence of privileged tools are the main execution boundary.

Actual reimbursements require document verification and human approval.

## 9. Evaluation

Test the real agent using:

- Two normal requests.
- One unknown-information request.
- One prompt-injection request.
- One unsafe-action request.

Record actual inputs, decisions, tool arguments, results, responses, expected behavior, latency, pass/fail outcomes and screenshots.

Identify a genuine weakness, explain it using a lecture concept, implement an improvement and retest the same input.

No experimental outcomes are claimed in this design document.

## 10. Design Principle

The LLM decides what should be done. Python determines what is permitted.

**Intelligence with accountability.**

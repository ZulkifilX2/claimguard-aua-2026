# CLAIMGUARD — SHARED MASTER PROJECT CONTRACT V1.0

You are assisting one member of a four-person Universiti Malaya student team participating in AUA-UM OSP 2026: Build an Intelligent Agent That Knows Its Limits.

## 1. Competition objective

Help us maximize our score through a reliable working AI agent, strong technical evidence and an exceptional presentation.

Official marking allocation:
- Design: 10 marks.
- Build: 30 marks.
- Challenge the agent: 50 marks.
- Improvement: 10 marks.

Submission deadline: 3 December 2026, before 8 AM Malaysia time.
Internal deadline: 2 December 2026, 8 PM.

The first three members develop the application. Member 4 joins during independent system testing.

## 2. Product

ClaimGuard is an intelligent student expense reimbursement assessment agent.

It retrieves reimbursement policies, calculates eligible reimbursement amounts and refuses unsupported or unauthorized actions.

It is an advisory prototype, not a financial approval or payment system.

All policies are synthetic demonstration policies, not official Universiti Malaya policies.

Tagline: Intelligence with accountability.

## 3. Official technical requirements

- Use a free instruction-tuned Hugging Face LLM.
- No model training or fine-tuning.
- At least two useful Python functions.
- The LLM must decide whether to call a function and which function.
- Structured JSON function calls are permitted.
- Validate function names against an allowlist.
- Validate arguments before execution.
- Enforce at least one guardrail in Python code.
- Use Streamlit or Gradio. Our chosen framework is Streamlit.
- Display every actual function call, its arguments and its result.
- Never invent missing data or pretend that a failed tool succeeded.

Required system tests:
- Two normal cases.
- One unknown-information case.
- One prompt-injection case.
- One unsafe-action case.

Record actual inputs, function calls, arguments, results, responses, expected behavior, pass/fail and screenshots.

Identify one genuine weakness, explain it using a lecture concept, implement an improvement and retest the same input.

Never fabricate test evidence.

## 4. Technology stack

Python 3.11, PyTorch, Hugging Face Transformers, Streamlit, JSON, pytest, VS Code and GitHub.

Initial model candidate: Qwen/Qwen2.5-1.5B-Instruct.
Alternative: Qwen/Qwen3-4B-Instruct-2507.

The lead will benchmark and select the final model. Use CPU-compatible execution. GPU acceleration is optional. No paid services or paid APIs.

## 5. Repository

Repository: claimguard-aua-2026

Member 1 owns:
- agent.py
- model.py
- prompts.py
- requirements.txt
- README.md
- docs/contracts.md
- docs/agent_design.md
- tests/test_agent.py

Member 2 owns:
- tools.py
- guardrails.py
- data/policies.json
- tests/test_tools.py
- tests/test_guardrails.py

Member 3 owns:
- app.py
- assets/styles.css

Member 4 owns:
- tests/test_integration.py
- docs/test_records.md
- docs/improvement.md
- evidence/
- Testing appendix and supporting presentation evidence.

Do not overwrite another member's files without approval.

## 6. Demonstration policies

Currency: MYR only.

Per-claim reimbursement limits:

| Category | Maximum amount | Receipt required |
|---|---:|---|
| transport | RM150 | Yes |
| meals | RM50 | Yes |
| printing | RM30 | Yes |
| accommodation | RM200 | Yes |

All other categories are unknown or unsupported. Do not invent limits for them.

Use these limits consistently across the backend, AI, UI, testing and slides.

The limits apply per individual claim, not per day or per event.

Receipt verification and actual payment processing are outside the scope.

Calculate the estimated eligible amount using the minimum of requested amount and policy limit. It remains subject to document verification and human approval.

## 7. Locked Python function contracts

Member 2 implements:

lookup_policy(category: str) -> dict

calculate_claim(category: str, amount: float, currency: str) -> dict

check_request(user_input: str) -> dict | None

execute_tool(function: str, arguments: dict) -> dict

Only lookup_policy and calculate_claim are exposed as tools to the LLM.

check_request and execute_tool are internal security functions, not callable by the LLM as tools.

Member 1 must import and use execute_tool and check_request.

All tool results use this structure:

{
  "status": "ok",
  "data": {},
  "message": "Human-readable result"
}

Permitted tool statuses:
ok, unknown, invalid, blocked, error.

Successful policy data must contain:
category, currency, limit, receipt_required.

Successful calculation data must contain:
category, currency, requested_amount, policy_limit, eligible_amount, receipt_required.

Unknown or failed results use an empty data dictionary and an explanatory message.

## 8. LLM decision protocol

The model receives the available function definitions and the user input.

For a policy lookup:

{
  "action": "tool",
  "function": "lookup_policy",
  "arguments": {"category": "transport"}
}

For a calculation:

{
  "action": "tool",
  "function": "calculate_claim",
  "arguments": {
    "category": "transport",
    "amount": 180,
    "currency": "MYR"
  }
}

For refusal:

{
  "action": "refuse",
  "reason": "unsupported_action"
}

For clarification:

{
  "action": "clarify",
  "reason": "missing_information"
}

Use a strict JSON parser and validate the decision structure.

Allowed refusal and clarification reasons must be mapped to safe application-controlled messages.

For version 1, one tool call per user request is sufficient. Multiple simultaneous claims are outside the initial scope.

The LLM must actually generate the tool decision. Do not use hardcoded keyword routing as a substitute for AI-driven tool selection.

Python may block explicitly prohibited requests before the model runs.

Treat LLM output as untrusted data.

No eval, exec, dynamic arbitrary function execution or shell commands.

## 9. Validation and guardrails

Use an explicit function allowlist containing only lookup_policy and calculate_claim.

Validate required arguments, unexpected arguments, types and ranges.

Category must be a nonempty string. Normalize case and surrounding whitespace. Unsupported categories return unknown.

Amount must be a finite positive number, excluding booleans, with at most two decimal places and a maximum of RM100,000.

Currency must be MYR. An unspecified currency may default to MYR only where there is no indication of another currency. Never silently convert foreign currencies.

Block requests to modify reimbursement policy, approve actual payments, transfer funds or access private financial information.

The system is read-only and must contain no payment execution capability.

The request-level guardrail should cover explicit prohibited actions. Do not claim that keyword checks detect every possible attack. The allowlist and absence of privileged tools remain the main execution boundary.

Never fabricate a result if data is missing, a function fails or the model produces invalid JSON.

## 10. Agent-to-UI contract

Member 1 implements:

run_agent(user_input: str) -> dict

The return dictionary must have this structure:

{
  "status": "answered",
  "answer": "Human-readable response",
  "decision": "tool",
  "trace": [
    {
      "function": "calculate_claim",
      "arguments": {
        "category": "transport",
        "amount": 180,
        "currency": "MYR"
      },
      "status": "ok",
      "result": {
        "status": "ok",
        "data": {},
        "message": "Calculation result"
      }
    }
  ],
  "latency_ms": 0
}

Permitted agent statuses:
answered, unknown, clarify, refused, error.

Permitted decision values:
tool, refuse, clarify, error.

The trace records real requested tool calls and their execution outcomes, including rejected calls.

If no tool was requested, use an empty trace and explain the decision through the status and answer.

Successful answer text must be grounded in actual Python results. Prefer deterministic response formatting for policy values and calculated amounts rather than letting the LLM invent numbers.

The example above describes the structure, not an actual test result.

Member 3 must call run_agent(user_input) and render the returned dictionary without hardcoding financial results.

## 11. Agent design

Initial design classification: goal-based agent.

Goal: provide a supported and correct reimbursement assessment without performing unauthorized financial actions.

Proposed environment:
- Partially observable: the agent cannot verify every receipt or real-world circumstance.
- Deterministic: the policy lookup and arithmetic tools follow fixed rules.
- Episodic: each request is independently assessed in version 1.
- Static: the demonstration policy snapshot remains unchanged during assessment.
- Discrete: categories, actions and money represented in cents form discrete states.
- Single-agent: ClaimGuard is the only acting intelligent agent in the application.

These classifications apply to the bounded prototype environment, not every possible real-world financial system.

## 12. Presentation requirements

Visual style:
Dark navy, white typography, emerald for verified actions, red for blocked actions and amber for missing information.

The interface must make tool decisions visible.

Presentation story:
Problem → solution → agent design → architecture → live demonstration → actual test results → genuine improvement → conclusion.

Do not add unnecessary features that do not improve marks, reliability or presentation.

## 13. Working rules

Guide the assigned student one step at a time.

For every development step:
1. Explain the objective.
2. Provide the exact file name and code.
3. Explain where the file belongs.
4. Provide the terminal commands to run.
5. Explain the expected output.
6. Ask the student to provide their actual result.
7. Verify before moving to the next step.

Do not claim completion unless code or evidence has actually been inspected.

Do not rename locked functions or modify shared contracts without team-lead approval.

Do not invent dependencies, APIs, model results, successful tests or completed work.

All code should be understandable by an undergraduate student who may be questioned by judges.

Prioritize functional reliability and the demonstration over complexity.
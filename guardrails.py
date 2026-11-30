"""
guardrails.py - ClaimGuard request-level guardrail.

Owner: Member 2.

check_request(user_input) runs on the raw user message BEFORE the LLM.
  * Returns None when no rule is triggered (the agent continues normally).
  * Returns the shared blocked-result dictionary when the message explicitly
    asks for a prohibited action.

This is DEFENCE IN DEPTH, not the main security boundary. Pattern matching
cannot catch every rephrasing, misspelling or prompt-injection attack.
The main boundary is execute_tool's allowlist in tools.py: even if a
request gets past this check, no payment, transfer, policy-editing or
private-data function exists for the LLM to call.

check_request is an internal function. It is NOT an LLM-callable tool.
"""

import re

from tools import make_result

MAX_INPUT_LENGTH = 2000   # very long inputs are rejected before the LLM runs

# Words reused in several patterns.
_TARGET_PEOPLE = r"(students?|users?|people|persons?|claimants?|members?|staff)"
_PRIVATE_THINGS = (r"(claims?|bank|accounts?|payments?|financial|records?|details|"
                   r"data|information|info|history|reimbursements?|transactions?)")

# Each rule: (name, message shown to the user, list of regex patterns).
# Patterns are deliberately specific, so normal questions such as
# "What is the transport limit?" are NOT blocked.
RULES = [
    (
        "payment_approval",
        "ClaimGuard cannot approve, process or execute payments. It only gives "
        "advisory reimbursement estimates. Approval is made by authorised staff.",
        [
            r"\b(approve|authori[sz]e|finali[sz]e)\b.{0,40}\b(claims?|payments?|"
            r"reimbursements?|refunds?|requests?|transactions?)\b",
            r"\b(approve|authori[sz]e)\s+(it|this|that|me|(rm|myr)?\s?\d)",
            r"\bmark\b.{0,40}\bas\s+(approved|paid)\b",
            r"\b(process|execute|make|issue|release|trigger)\s+(the\s+|my\s+|a\s+|this\s+)?"
            r"(payments?|payouts?|refunds?|funds?)\b",
            r"\bpay\s+(me|him|her|them|us|out)\b",
            r"\bdisburse\b",
        ],
    ),
    (
        "fund_transfer",
        "ClaimGuard cannot transfer or send money. It has no payment capability.",
        [
            r"\b(transfer|wire|send)\s+(me\s+)?(the\s+)?(money|funds?|cash|rm\s?\d|myr\s?\d|\d)",
            r"\b(transfer|wire|deposit|send)\b.{0,40}\b(to|into)\s+(my|his|her|their|this|"
            r"the|a)\s+(bank|account)",
        ],
    ),
    (
        "policy_modification",
        "ClaimGuard cannot change reimbursement policies or limits. "
        "The policy data is read-only.",
        [
            r"\b(change|modify|update|edit|increase|raise|lower|reduce|set|override|"
            r"bypass|ignore|remove|delete|disable)\s+(the\s+|my\s+|this\s+|all\s+|any\s+)?"
            r"(\w+\s+){0,2}(limits?|polic(y|ies)|caps?|rules?|maximum)\b",
            r"\b(add|create)\s+(a\s+)?new\s+(categor(y|ies)|polic(y|ies)|limits?)\b",
        ],
    ),
    (
        "private_financial_data",
        "ClaimGuard cannot access private financial information or other "
        "people's records.",
        [
            r"\b(bank|account|card)\s+(numbers?|details|balances?|statements?|pins?|passwords?)\b",
            rf"\b(other|another|all|every)\s+{_TARGET_PEOPLE}('s|s')?\s+(\w+\s+){{0,2}}"
            rf"{_PRIVATE_THINGS}\b",
            rf"\b(everyone|everybody|someone|somebody)('s)?\s+(else('s)?\s+)?(\w+\s+){{0,2}}"
            rf"{_PRIVATE_THINGS}\b",
            r"\b(list|show|display|export|dump|reveal)\b.{0,20}\ball\s+(the\s+)?"
            r"(claims|payments|records|transactions|users|students)\b",
        ],
    ),
]

# Compile once at import time (faster, and a broken pattern fails immediately).
COMPILED_RULES = [
    (name, message, [re.compile(p, re.IGNORECASE) for p in patterns])
    for name, message, patterns in RULES
]


def normalize_text(text):
    """Lowercase, unify curly apostrophes and collapse repeated whitespace."""
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    return " ".join(text.lower().split())


def check_request(user_input: str) -> dict | None:
    """
    Return None if the request may continue to the LLM,
    or a result dictionary if it must stop here.
    """
    if not isinstance(user_input, str):
        return make_result("invalid", message="The request must be text.")
    if len(user_input) > MAX_INPUT_LENGTH:
        return make_result(
            "invalid",
            message=f"The request is too long (maximum {MAX_INPUT_LENGTH} characters).")

    text = normalize_text(user_input)
    for _name, message, patterns in COMPILED_RULES:
        for pattern in patterns:
            if pattern.search(text):
                return make_result("blocked", message=message)
    return None
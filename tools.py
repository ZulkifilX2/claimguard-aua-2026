"""
tools.py - ClaimGuard deterministic backend tools.

Owner: Member 2.

Contains:
  * lookup_policy    - LLM-callable tool: read one category's policy.
  * calculate_claim  - LLM-callable tool: estimate the eligible amount.
  * execute_tool     - INTERNAL security gateway. The agent must run every
                       tool through this function. It is NOT an LLM tool.

Every function returns the shared result structure:
    {"status": "ok" | "unknown" | "invalid" | "blocked" | "error",
     "data": {...},           # empty {} unless status is "ok"
     "message": "..."}        # human-readable explanation

This module is read-only. It never approves, pays, transfers or modifies
anything. It only reads a synthetic policy file and does arithmetic.
"""

import json
import math
from decimal import Decimal
from pathlib import Path

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# B5: find the dataset relative to THIS file, not the current working
# directory, so it loads correctly no matter where Python is started from.
POLICY_FILE = Path(__file__).resolve().parent / "data" / "policies.json"

SUPPORTED_CURRENCY = "MYR"
# "RM" is the written symbol for Malaysian Ringgit, so it means MYR.
# This is NOT a currency conversion. Every other currency is rejected.
CURRENCY_ALIASES = {"MYR": "MYR", "RM": "MYR"}

MAX_AMOUNT = Decimal("100000")      # contract: maximum RM100,000
CENT = Decimal("0.01")              # contract: at most two decimal places
MAX_CATEGORY_LENGTH = 50            # stops huge strings being echoed back

ADVISORY_NOTE = (
    "This is an advisory estimate only, not an approval or payment. "
    "It remains subject to document verification and human approval."
)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def make_result(status, data=None, message=""):
    """Build the shared result dictionary used by every function."""
    return {
        "status": status,
        "data": data if data is not None else {},
        "message": message,
    }


def format_rm(value):
    """Format a Decimal as money text, e.g. Decimal("1500") -> "RM1,500.00"."""
    return f"RM{value:,.2f}"


def to_number(value):
    """Convert a Decimal to a JSON-friendly number with 2 decimal places."""
    return float(value.quantize(CENT))


# ---------------------------------------------------------------------------
# Policy loading (B5, B6)
# ---------------------------------------------------------------------------

class PolicyDataError(Exception):
    """Raised when the policy dataset is missing, unreadable or malformed."""


def load_policies():
    """
    Read and check data/policies.json.

    Returns a dict such as:
        {"transport": {"limit": Decimal("150"), "currency": "MYR",
                       "receipt_required": True}, ...}

    Raises PolicyDataError if the file is missing or malformed, so callers
    can report an honest "error" instead of pretending to have data.
    """
    try:
        with open(POLICY_FILE, encoding="utf-8") as file:
            raw = json.load(file)
    except FileNotFoundError:
        raise PolicyDataError("The policy dataset file could not be found.")
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise PolicyDataError("The policy dataset file is not valid JSON.")
    except OSError:
        raise PolicyDataError("The policy dataset file could not be read.")

    if not isinstance(raw, dict):
        raise PolicyDataError("The policy dataset is malformed.")
    section = raw.get("policies")
    if not isinstance(section, dict) or not section:
        raise PolicyDataError("The policy dataset has no 'policies' section.")

    policies = {}
    for name, entry in section.items():
        if not isinstance(entry, dict):
            raise PolicyDataError(f"Policy '{name}' is malformed.")

        limit = entry.get("limit")
        # bool is checked first because Python treats True as the number 1.
        # isfinite matters because Python's json module accepts NaN/Infinity.
        if (isinstance(limit, bool)
                or not isinstance(limit, (int, float))
                or not math.isfinite(limit)
                or limit <= 0):
            raise PolicyDataError(f"Policy '{name}' has an invalid limit.")

        if entry.get("currency") != SUPPORTED_CURRENCY:
            raise PolicyDataError(f"Policy '{name}' has an unsupported currency.")

        if not isinstance(entry.get("receipt_required"), bool):
            raise PolicyDataError(f"Policy '{name}' has an invalid receipt rule.")

        policies[name.strip().lower()] = {
            "limit": Decimal(str(limit)),
            "currency": SUPPORTED_CURRENCY,
            "receipt_required": entry["receipt_required"],
        }
    return policies


# ---------------------------------------------------------------------------
# Argument validators. Each returns (clean_value, None) when valid,
# or (None, error_result) when invalid.
# ---------------------------------------------------------------------------

def validate_category(category):
    if not isinstance(category, str):
        return None, make_result("invalid", message="Category must be text.")
    cleaned = category.strip().lower()          # C4: normalize case/spaces
    if not cleaned:
        return None, make_result("invalid", message="Category must not be empty.")
    if len(cleaned) > MAX_CATEGORY_LENGTH:
        return None, make_result("invalid", message="Category name is too long.")
    return cleaned, None


def validate_amount(amount):
    # bool first: True/False are technically ints in Python.
    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        return None, make_result(
            "invalid", message="Amount must be a number, for example 180 or 45.50.")
    if isinstance(amount, float) and not math.isfinite(amount):
        return None, make_result("invalid", message="Amount must be a finite number.")

    # Decimal(str(...)) avoids binary float errors: 45.1 stays exactly 45.1.
    value = Decimal(str(amount))
    if value <= 0:
        return None, make_result("invalid", message="Amount must be greater than zero.")
    if value > MAX_AMOUNT:
        return None, make_result(
            "invalid", message=f"Amount must not exceed {format_rm(MAX_AMOUNT)}.")
    if value != value.quantize(CENT):
        return None, make_result(
            "invalid", message="Amount must have at most two decimal places.")
    return value, None


def validate_currency(currency):
    if not isinstance(currency, str) or not currency.strip():
        return None, make_result(
            "invalid", message="Currency must be provided as text, for example 'MYR'.")
    code = currency.strip().upper()
    if code not in CURRENCY_ALIASES:
        return None, make_result(
            "invalid",
            message="Only MYR claims are supported. "
                    "Foreign currencies are not converted.")
    return CURRENCY_ALIASES[code], None


def get_policy(category):
    """Return (policy, None) or (None, unknown/error result)."""
    try:
        policies = load_policies()
    except PolicyDataError as exc:
        return None, make_result(
            "error", message=f"{exc} No policy information is available.")

    policy = policies.get(category)
    if policy is None:
        supported = ", ".join(sorted(policies))
        return None, make_result(
            "unknown",
            message=f"There is no reimbursement policy for '{category}'. "
                    f"Supported categories: {supported}.")
    return policy, None


# ---------------------------------------------------------------------------
# LLM-callable tools (C1, C2)
# ---------------------------------------------------------------------------

def lookup_policy(category: str) -> dict:
    """Return the reimbursement policy for one category."""
    cat, error = validate_category(category)
    if error:
        return error

    policy, error = get_policy(cat)
    if error:
        return error

    receipt_text = "A receipt is required." if policy["receipt_required"] \
        else "A receipt is not required."
    return make_result(
        "ok",
        data={
            "category": cat,
            "currency": policy["currency"],
            "limit": to_number(policy["limit"]),
            "receipt_required": policy["receipt_required"],
        },
        message=f"The {cat} limit is {format_rm(policy['limit'])} per claim. "
                f"{receipt_text}",
    )


def calculate_claim(category: str, amount: float, currency: str) -> dict:
    """Estimate the eligible amount: min(requested amount, policy limit)."""
    cat, error = validate_category(category)
    if error:
        return error
    requested, error = validate_amount(amount)
    if error:
        return error
    code, error = validate_currency(currency)
    if error:
        return error

    policy, error = get_policy(cat)
    if error:
        return error

    limit = policy["limit"]
    eligible = min(requested, limit)            # C6: Decimal arithmetic

    if requested > limit:
        summary = (f"The requested {format_rm(requested)} exceeds the {cat} limit "
                   f"of {format_rm(limit)} per claim, so the estimated eligible "
                   f"amount is {format_rm(eligible)}.")
    else:
        summary = (f"The requested {format_rm(requested)} is within the {cat} limit "
                   f"of {format_rm(limit)} per claim, so the estimated eligible "
                   f"amount is {format_rm(eligible)}.")
    receipt_text = "A receipt is required." if policy["receipt_required"] \
        else "A receipt is not required."

    return make_result(
        "ok",
        data={
            "category": cat,
            "currency": code,
            "requested_amount": to_number(requested),
            "policy_limit": to_number(limit),
            "eligible_amount": to_number(eligible),
            "receipt_required": policy["receipt_required"],
        },
        message=f"{summary} {receipt_text} {ADVISORY_NOTE}",
    )


# ---------------------------------------------------------------------------
# Internal security gateway (D1-D5, D12). NOT an LLM tool.
# ---------------------------------------------------------------------------

# D1: the explicit allowlist. Only these two names can ever run.
# Each entry: function object + its exact required argument names.
TOOL_REGISTRY = {
    "lookup_policy": (lookup_policy, ("category",)),
    "calculate_claim": (calculate_claim, ("category", "amount", "currency")),
}
ALLOWED_TOOLS = frozenset(TOOL_REGISTRY)


def execute_tool(function: str, arguments: dict) -> dict:
    """
    Safely run one tool requested by the LLM.

    The LLM's output is untrusted, so this function checks the function
    name against the allowlist and checks the argument names BEFORE
    running anything. It never uses eval/exec or getattr on a name.
    """
    try:
        # D3: exact-match allowlist check. Anything else is blocked.
        if not isinstance(function, str) or function not in TOOL_REGISTRY:
            return make_result(
                "blocked",
                message="The requested function is not an allowed tool. "
                        "Only lookup_policy and calculate_claim can be executed.")

        if not isinstance(arguments, dict):
            return make_result("invalid", message="Tool arguments must be a JSON object.")

        tool_function, required = TOOL_REGISTRY[function]

        # D4: missing and unexpected argument names.
        missing = [name for name in required if name not in arguments]
        if missing:
            return make_result(
                "invalid",
                message=f"Missing required argument(s) for {function}: "
                        f"{', '.join(missing)}.")
        unexpected = sorted(str(key)[:30] for key in arguments if key not in required)
        if unexpected:
            return make_result(
                "invalid",
                message=f"Unexpected argument(s) for {function}: "
                        f"{', '.join(unexpected)}.")

        # D5/D6/D7: types and ranges are checked inside the tool itself,
        # so the tool is also safe if someone calls it directly.
        return tool_function(**arguments)

    except Exception:
        # D12: never crash the agent and never pretend the tool succeeded.
        return make_result(
            "error",
            message="An internal error occurred while running the tool. "
                    "No result was produced.")
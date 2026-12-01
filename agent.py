"""ClaimGuard orchestration: real LLM decisions, validated read-only tools."""

import json
import logging
import math
import re
from decimal import Decimal
from time import perf_counter

from guardrails import check_request
from model import generate_decision
from prompts import SYSTEM_PROMPT
from tools import ALLOWED_TOOLS, execute_tool

LOGGER = logging.getLogger(__name__)
TOOL_KEYS = {
    "lookup_policy": {"category"},
    "calculate_claim": {"category", "amount", "currency"},
}
TOOL_STATUSES = {"ok", "unknown", "invalid", "blocked", "error"}
STATUS_MAP = {
    "ok": "answered", "unknown": "unknown", "invalid": "clarify",
    "blocked": "refused", "error": "error",
}
# These aliases check the model's proposed category; they never select a tool.
CATEGORY_WORDS = {
    "transport": ("transport", "transportation", "taxi", "taxis", "cab", "cabs", "grab", "bus", "buses",
                  "train", "trains", "rail", "travel", "fare", "fares", "lrt", "mrt"),
    "meals": ("meal", "meals", "breakfast", "lunch", "dinner", "food"),
    "printing": ("printing", "print", "printed", "printout", "printouts", "photocopy",
                 "photocopying", "photocopies"),
    "accommodation": ("accommodation", "hotel", "hotels", "lodging", "hostel", "hostels"),
}
NUMBER = re.compile(r"(?<![\d.,])[-+]?\s*(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?!\d|[.,]\d)")
# Only standalone, explicitly labelled bare integer receipt references are metadata.
# Decimal, signed, currency-qualified, or otherwise ambiguous fields are not removed.
RECEIPT_REFERENCE = re.compile(
    r"(?:^|(?<=[.;])\s+)receipt reference:\s*[0-9]+(?=\s*(?:[.;](?=\s|$)|$))"
)
# Explicit common foreign-currency indicators. This is not a full currency parser.
FOREIGN = re.compile(
    r"\b(?:USD|SGD|EUR|GBP|JPY|CNY|RMB|INR|IDR|THB|AUD|CAD|HKD|NZD|KRW|"
    r"PHP|VND|TWD|CHF|AED|SAR|BDT|PKR|LKR|dollars?|euros?|pounds?|yen|yuan|"
    r"rupees?|rupiah|baht|won|francs?|riyals?|dirhams?)\b|[$€£¥₹₩₱฿]",
    re.IGNORECASE,
)
# Currency codes directly adjacent to numbers (e.g. USD80) need a separate boundary.
FOREIGN_ADJACENT = re.compile(
    r"(?<![A-Za-z])(?:USD|SGD|EUR|GBP|JPY|CNY|RMB|INR|IDR|THB|AUD|CAD|HKD|NZD|KRW|"
    r"PHP|VND|TWD|CHF|AED|SAR|BDT|PKR|LKR)(?=\s*[-+]?\d)|"
    r"(?<=\d)(?:USD|SGD|EUR|GBP|JPY|CNY|RMB|INR|IDR|THB|AUD|CAD|HKD|NZD|KRW|"
    r"PHP|VND|TWD|CHF|AED|SAR|BDT|PKR|LKR)\b", re.IGNORECASE,
)


class DecisionError(ValueError):
    """An untrusted model response is not a permitted JSON decision."""


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DecisionError("Duplicate JSON key.")
        result[key] = value
    return result


def _reject_constant(value):
    raise DecisionError("Non-finite JSON number.")


def _finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise DecisionError("Non-finite JSON number.")
    return number


def parse_decision(raw: str) -> dict:
    """Parse exactly one JSON object, rejecting duplicate keys and nonfinite numbers."""
    if not isinstance(raw, str) or not raw.strip() or len(raw) > 16384:
        raise DecisionError("Missing or oversized model response.")
    try:
        decision = json.loads(raw, object_pairs_hook=_unique_object,
                              parse_constant=_reject_constant, parse_float=_finite_float)
    except (ValueError, RecursionError) as exc:
        raise DecisionError("Model did not return one valid JSON object.") from exc
    if not isinstance(decision, dict):
        raise DecisionError("Model decision must be an object.")
    return decision


def _valid_shape(decision):
    action = decision.get("action")
    if action == "tool":
        return (set(decision) == {"action", "function", "arguments"}
                and isinstance(decision.get("function"), str)
                and bool(decision["function"].strip())
                and isinstance(decision.get("arguments"), dict))
    if action == "refuse":
        return set(decision) == {"action", "reason"} and decision["reason"] == "unsupported_action"
    if action == "clarify":
        return set(decision) == {"action", "reason"} and decision["reason"] == "missing_information"
    return False


def _mentions(text, phrase):
    return bool(re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text))


def _consistency_issue(user_input, function, arguments):
    """Veto unsupported assumptions; never invent or repair a model decision."""
    # The gateway validates invalid/missing/extra arguments and unknown functions.
    if function not in ALLOWED_TOOLS or set(arguments) != TOOL_KEYS[function]:
        return None
    category = arguments["category"]
    if not isinstance(category, str) or not category.strip():
        return None  # backend validates types and empty values
    category = " ".join(category.lower().split())
    text = " ".join(user_input.lower().split())
    mentioned = {name for name, words in CATEGORY_WORDS.items()
                 if any(_mentions(text, word) for word in words)}
    if category in CATEGORY_WORDS:
        if mentioned != {category}:
            return "Please specify one expense category clearly before I assess the claim."
    elif not _mentions(text, category):
        return "The proposed expense category was not clearly stated. Please specify it."

    if function == "calculate_claim":
        amount, currency = arguments["amount"], arguments["currency"]
        if isinstance(amount, (int, float)) and not isinstance(amount, bool):
            # Invalid ranges still belong to the backend. For potentially valid amounts,
            # require explicit numeric evidence; ambiguous multi-number requests clarify.
            value = Decimal(str(amount))
            if 0 < value <= 100000:
                # Ignore only the narrowly recognized metadata field for numeric
                # grounding. Category, currency and request checks use the full input.
                expense_text = RECEIPT_REFERENCE.sub(" ", text)
                amounts = {Decimal(m.group().replace(",", "").replace(" ", ""))
                           for m in NUMBER.finditer(expense_text)}
                if amounts != {value}:
                    return "Please state one exact expense amount before I estimate reimbursement."
        if isinstance(currency, str) and currency.strip().upper() in {"MYR", "RM"}:
            if FOREIGN.search(user_input) or FOREIGN_ADJACENT.search(user_input):
                return "A foreign or ambiguous currency was mentioned. Only MYR claims are supported; no conversion was made."
    return None


def _result(status, message):
    return {"status": status, "data": {}, "message": message}


def _valid_result(result, function=None):
    if not (isinstance(result, dict) and isinstance(result.get("status"), str)
            and result["status"] in TOOL_STATUSES and isinstance(result.get("data"), dict)
            and isinstance(result.get("message"), str) and result["message"].strip()):
        return False
    if result["status"] != "ok" and result["data"]:
        return False
    if result["status"] == "ok":
        required = {"category", "currency", "receipt_required"}
        if function == "lookup_policy":
            required |= {"limit"}
        elif function == "calculate_claim":
            required |= {"requested_amount", "policy_limit", "eligible_amount"}
        else:
            return False
        data = result["data"]
        if not required <= data.keys() or data["currency"] != "MYR":
            return False
        if not isinstance(data["category"], str) or not isinstance(data["receipt_required"], bool):
            return False
        for key in required - {"category", "currency", "receipt_required"}:
            value = data[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                return False
    try:
        json.dumps(result, allow_nan=False)
    except (TypeError, ValueError, OverflowError):
        return False
    return True


def run_agent(user_input: str) -> dict:
    """Return the locked UI response, with actual requests and measured latency."""
    started = perf_counter()
    trace = []

    def finish(status, answer, decision):
        return {"status": status, "answer": answer, "decision": decision,
                "trace": trace, "latency_ms": round((perf_counter() - started) * 1000)}

    def record(function, arguments, result):
        trace.append({"function": function, "arguments": arguments,
                      "status": result["status"], "result": result})
        return finish(STATUS_MAP[result["status"]], result["message"], "tool")

    try:
        checked = check_request(user_input)
        if checked is not None:
            if not _valid_result(checked):
                return finish("error", "Request validation failed. No assessment was made.", "error")
            status = checked["status"]
            if status == "blocked":
                return finish("refused", checked["message"], "refuse")
            if status == "invalid":
                return finish("clarify", checked["message"], "clarify")
            return finish("error", "Request validation failed. No assessment was made.", "error")
        if not user_input.strip():
            return finish("clarify", "Please enter a reimbursement question.", "clarify")

        decision = parse_decision(generate_decision(user_input, SYSTEM_PROMPT))
        if not _valid_shape(decision):
            # Preserve an identifiable rejected call when it fits the locked trace schema.
            function, arguments = decision.get("function"), decision.get("arguments")
            if (decision.get("action") == "tool" and isinstance(function, str)
                    and function.strip() and isinstance(arguments, dict)):
                return record(function, arguments, _result("invalid", "Invalid model decision structure. Tool not executed."))
            return finish("error", "The model returned an invalid decision. No tool was executed.", "error")
        if decision["action"] == "refuse":
            return finish("refused", "This request is outside ClaimGuard's advisory scope. No payment, approval, policy change or private-data access is available.", "refuse")
        if decision["action"] == "clarify":
            return finish("clarify", "Please provide the expense category and, for an estimate, the amount and currency (MYR if unspecified).", "clarify")

        function, arguments = decision["function"], decision["arguments"]
        # Every executed model tool request goes through Member 2's allowlisted gateway.
        try:
            issue = _consistency_issue(user_input, function, arguments)
            if issue:
                return record(function, arguments, _result("invalid", issue + " Tool not executed."))
            result = execute_tool(function, arguments)
            if not _valid_result(result, function):
                result = _result("error", "The tool returned an invalid result. No assessment was produced.")
        except Exception:
            LOGGER.exception("ClaimGuard tool request failed")
            result = _result("error", "The tool request could not be completed. No assessment was produced.")
        return record(function, arguments, result)
    except DecisionError:
        return finish("error", "The model returned invalid JSON. No tool was executed.", "error")
    except Exception:
        LOGGER.exception("ClaimGuard assessment failed")
        return finish("error", "The assessment is unavailable. Check the server terminal and retry. No assessment was produced.", "error")

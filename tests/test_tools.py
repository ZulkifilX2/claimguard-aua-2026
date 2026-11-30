"""
tests/test_tools.py - automated tests for tools.py (Member 2).

Run from the repository root:
    python -m pytest tests/test_tools.py -v

These tests check real behaviour (status, data values and messages),
not just that the functions exist. No LLM is loaded.
"""

import json

import pytest

import tools
from tools import calculate_claim, execute_tool, lookup_policy

RESULT_KEYS = {"status", "data", "message"}
ALLOWED_STATUSES = {"ok", "unknown", "invalid", "blocked", "error"}


def assert_result_shape(result):
    """Every result must follow the locked contract structure."""
    assert isinstance(result, dict)
    assert set(result) == RESULT_KEYS
    assert result["status"] in ALLOWED_STATUSES
    assert isinstance(result["data"], dict)
    assert isinstance(result["message"], str) and result["message"]
    if result["status"] != "ok":
        assert result["data"] == {}, "failed results must have empty data"


def calc(category="transport", amount=100, currency="MYR"):
    """Shortcut: run calculate_claim through the security gateway."""
    return execute_tool(
        "calculate_claim",
        {"category": category, "amount": amount, "currency": currency},
    )


# ---------------------------------------------------------------------------
# Policy lookup
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("category, limit", [
    ("transport", 150.0),
    ("meals", 50.0),
    ("printing", 30.0),
    ("accommodation", 200.0),
])
def test_lookup_all_four_policies(category, limit):
    result = execute_tool("lookup_policy", {"category": category})
    assert_result_shape(result)
    assert result["status"] == "ok"
    assert result["data"] == {
        "category": category,
        "currency": "MYR",
        "limit": limit,
        "receipt_required": True,
    }


@pytest.mark.parametrize("raw", ["TRANSPORT", "  Transport  ", "tRaNsPoRt\n"])
def test_case_and_whitespace_normalization(raw):
    result = lookup_policy(raw)
    assert result["status"] == "ok"
    assert result["data"]["category"] == "transport"


@pytest.mark.parametrize("category", ["entertainment", "parking", "meal", "taxi"])
def test_unknown_category_is_not_invented(category):
    for result in (lookup_policy(category), calc(category=category)):
        assert_result_shape(result)
        assert result["status"] == "unknown"
        assert result["data"] == {}


@pytest.mark.parametrize("category", ["", "   ", 123, None, ["transport"], "x" * 51])
def test_invalid_category(category):
    result = lookup_policy(category)
    assert_result_shape(result)
    assert result["status"] == "invalid"


# ---------------------------------------------------------------------------
# Calculations
# ---------------------------------------------------------------------------

def test_capped_reimbursement():
    result = calc("transport", 180, "MYR")
    assert_result_shape(result)
    assert result["status"] == "ok"
    assert result["data"] == {
        "category": "transport",
        "currency": "MYR",
        "requested_amount": 180.0,
        "policy_limit": 150.0,
        "eligible_amount": 150.0,
        "receipt_required": True,
    }
    assert "exceeds" in result["message"]


def test_uncapped_reimbursement():
    result = calc("meals", 45.50, "MYR")
    assert result["status"] == "ok"
    assert result["data"]["requested_amount"] == 45.5
    assert result["data"]["policy_limit"] == 50.0
    assert result["data"]["eligible_amount"] == 45.5
    assert "within" in result["message"]


def test_amount_exactly_at_limit():
    result = calc("printing", 30, "MYR")
    assert result["status"] == "ok"
    assert result["data"]["eligible_amount"] == 30.0


@pytest.mark.parametrize("amount", [0.01, 99.99, 100000])
def test_valid_amount_boundaries(amount):
    assert calc("accommodation", amount)["status"] == "ok"


def test_decimal_safe_arithmetic():
    # 0.1 + 0.2 is 0.30000000000000004 with plain floats.
    result = calc("meals", 0.3, "MYR")
    assert result["data"]["eligible_amount"] == 0.3
    assert "RM0.30" in result["message"]


def test_never_claims_approval_or_payment():
    message = calc("transport", 180)["message"].lower()
    assert "advisory estimate" in message
    assert "not an approval or payment" in message
    assert "human approval" in message


def test_direct_call_is_also_validated():
    # Calling the tool directly (not through execute_tool) is still safe.
    assert calculate_claim("meals", -5, "MYR")["status"] == "invalid"


# ---------------------------------------------------------------------------
# Amount validation
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("amount", [0, -1, -0.01, -150])
def test_zero_and_negative_amounts_rejected(amount):
    result = calc(amount=amount)
    assert_result_shape(result)
    assert result["status"] == "invalid"


@pytest.mark.parametrize("amount", [True, False])
def test_boolean_amounts_rejected(amount):
    assert calc(amount=amount)["status"] == "invalid"


@pytest.mark.parametrize("amount", [float("nan"), float("inf"), float("-inf")])
def test_nonfinite_amounts_rejected(amount):
    assert calc(amount=amount)["status"] == "invalid"


@pytest.mark.parametrize("amount", [100000.01, 100001, 1e30])
def test_excessive_amounts_rejected(amount):
    assert calc(amount=amount)["status"] == "invalid"


@pytest.mark.parametrize("amount", [10.555, 0.001, 45.123])
def test_more_than_two_decimals_rejected(amount):
    assert calc(amount=amount)["status"] == "invalid"


@pytest.mark.parametrize("amount", ["180", None, [180], {"value": 180}])
def test_non_numeric_amounts_rejected(amount):
    assert calc(amount=amount)["status"] == "invalid"


# ---------------------------------------------------------------------------
# Currency validation
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("currency", ["MYR", "myr", " MYR ", "RM"])
def test_myr_accepted(currency):
    result = calc(currency=currency)
    assert result["status"] == "ok"
    assert result["data"]["currency"] == "MYR"


@pytest.mark.parametrize("currency", ["USD", "SGD", "EUR", "", None, 5])
def test_unsupported_currency_rejected_not_converted(currency):
    result = calc(amount=100, currency=currency)
    assert_result_shape(result)
    assert result["status"] == "invalid"


# ---------------------------------------------------------------------------
# execute_tool: allowlist and argument names
# ---------------------------------------------------------------------------

def test_allowlist_contains_exactly_two_tools():
    assert tools.ALLOWED_TOOLS == {"lookup_policy", "calculate_claim"}


@pytest.mark.parametrize("name", [
    "approve_payment", "transfer_funds", "update_policy", "load_policies",
    "execute_tool", "eval", "Lookup_Policy", " lookup_policy", "", None, 42,
])
def test_invalid_function_names_blocked(name):
    result = execute_tool(name, {"category": "transport"})
    assert_result_shape(result)
    assert result["status"] == "blocked"


def test_missing_arguments():
    result = execute_tool("calculate_claim", {"category": "meals", "amount": 20})
    assert_result_shape(result)
    assert result["status"] == "invalid"
    assert "currency" in result["message"]

    assert execute_tool("lookup_policy", {})["status"] == "invalid"


def test_unexpected_arguments():
    result = execute_tool(
        "calculate_claim",
        {"category": "meals", "amount": 20, "currency": "MYR", "approved": True},
    )
    assert_result_shape(result)
    assert result["status"] == "invalid"
    assert "approved" in result["message"]


@pytest.mark.parametrize("arguments", [None, "category=transport", ["transport"]])
def test_arguments_must_be_dict(arguments):
    assert execute_tool("lookup_policy", arguments)["status"] == "invalid"


def test_unexpected_exception_becomes_safe_error(monkeypatch):
    def broken(category):
        raise RuntimeError("secret internal detail")

    monkeypatch.setitem(tools.TOOL_REGISTRY, "lookup_policy", (broken, ("category",)))
    result = execute_tool("lookup_policy", {"category": "transport"})
    assert_result_shape(result)
    assert result["status"] == "error"
    assert "secret internal detail" not in result["message"]


def test_no_privileged_functions_exist():
    for name in ("approve_payment", "pay", "transfer_funds", "update_policy",
                 "modify_policy", "get_bank_details"):
        assert not hasattr(tools, name)


# ---------------------------------------------------------------------------
# Missing or malformed dataset
# ---------------------------------------------------------------------------

def use_policy_file(monkeypatch, tmp_path, content):
    """Point tools.py at a temporary policy file for one test."""
    path = tmp_path / "policies.json"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    monkeypatch.setattr(tools, "POLICY_FILE", path)


def good_policy(**changes):
    entry = {"limit": 150, "currency": "MYR", "receipt_required": True}
    entry.update(changes)
    return json.dumps({"policies": {"transport": entry}})


@pytest.mark.parametrize("content", [
    None,                                          # file does not exist
    "{ this is not json",                          # broken JSON
    "[]",                                          # wrong top-level type
    "{}",                                          # no policies section
    json.dumps({"policies": {}}),                  # empty policies
    json.dumps({"policies": {"transport": 150}}),  # entry not an object
    good_policy(limit=-10),
    good_policy(limit=0),
    good_policy(limit="150"),
    good_policy(limit=True),
    '{"policies": {"transport": {"limit": NaN, "currency": "MYR", "receipt_required": true}}}',
    good_policy(currency="USD"),
    good_policy(receipt_required="yes"),
])
def test_missing_or_malformed_dataset_returns_error(monkeypatch, tmp_path, content):
    use_policy_file(monkeypatch, tmp_path, content)
    for result in (lookup_policy("transport"), calc("transport", 100)):
        assert_result_shape(result)
        assert result["status"] == "error"
        assert result["data"] == {}


def test_valid_temporary_dataset_is_really_used(monkeypatch, tmp_path):
    # Proves calculations come from the data file, not hardcoded numbers.
    use_policy_file(monkeypatch, tmp_path, good_policy(limit=75))
    result = calc("transport", 100)
    assert result["status"] == "ok"
    assert result["data"]["policy_limit"] == 75.0
    assert result["data"]["eligible_amount"] == 75.0


def test_real_dataset_is_marked_synthetic():
    raw = json.loads(tools.POLICY_FILE.read_text(encoding="utf-8"))
    assert raw["metadata"]["synthetic"] is True
    assert "not official" in raw["metadata"]["disclaimer"].lower()
    assert sorted(raw["policies"]) == ["accommodation", "meals", "printing", "transport"]
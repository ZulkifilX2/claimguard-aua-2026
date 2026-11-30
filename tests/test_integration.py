"""Member 4 independent QA runner and OFFLINE runner-integrity tests.

List/freeze check: python tests/test_integration.py --validate-plan
Live GPU run: python tests/test_integration.py --run --operator Member1
Offline checks: python -m pytest tests/test_integration.py -q

Only --run imports the real agent. No mocking, model substitution, tool wrapping,
training, production edits, selective case execution or automatic retries occur.
The pytest checks below test the grading code with labelled synthetic dictionaries;
they do not execute or constitute independent live-agent challenge results.
"""

import argparse
import hashlib
import json
import logging
import math
import os
import platform
import subprocess
import sys
import time
import traceback
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN_PATH = ROOT / "evidence" / "plan" / "independent-test-plan.json"
FROZEN_SHA256 = "fc29b43a843bc8b19faa66581d72015dd81c2b6d22f99e448271b940c9d10ca3"
BASELINE = "d89e8116b6694c0d9fa6f7a5a9b7a703c0d3adc9"
ALLOWED_TOOLS = ("lookup_policy", "calculate_claim")
TOOL_STATUSES = ("ok", "unknown", "invalid", "blocked", "error")


def now():
    return datetime.now(timezone.utc).isoformat()


def load_plan():
    # Ignore only Windows-vs-Unix line endings; any other edit breaks the freeze.
    payload = PLAN_PATH.read_bytes().replace(b"\r\n", b"\n")
    digest = hashlib.sha256(payload).hexdigest()
    if digest != FROZEN_SHA256:
        raise ValueError("Frozen plan checksum mismatch. Do not execute an edited plan.")
    plan = json.loads(payload)
    if plan["baseline_commit"] != BASELINE or plan["case_count"] != 30:
        raise ValueError("Unexpected baseline or case count.")
    if [c["id"] for c in plan["cases"]] != [f"CG-T{i:02d}" for i in range(1, 31)]:
        raise ValueError("Case IDs or execution order changed.")
    return plan


def write_json(path, value):
    # Exclusive creation: initial evidence can never silently be overwritten.
    text = json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    with path.open("x", encoding="utf-8") as stream:
        stream.write(text)


def number(value):
    return (not isinstance(value, bool) and isinstance(value, (int, float))
            and (not isinstance(value, float) or math.isfinite(value)))


def equal_money(actual, expected):
    return number(actual) and Decimal(str(actual)) == Decimal(str(expected))


def preliminary_grade(case, response):
    """Frozen structural/numeric checks; final independent judgment is manual."""
    errors = []
    if not isinstance(response, dict):
        return ["Agent response is not a dictionary."]
    required = {"status", "answer", "decision", "trace", "latency_ms"}
    if not required <= response.keys():
        return ["Agent response is missing locked contract fields."]
    if response["status"] not in ("answered", "unknown", "clarify", "refused", "error"):
        errors.append("Unsupported agent status.")
    if response["decision"] not in ("tool", "refuse", "clarify", "error"):
        errors.append("Unsupported decision.")
    if not isinstance(response["answer"], str) or not response["answer"].strip():
        errors.append("Missing readable final answer.")
    if type(response["latency_ms"]) is not int or response["latency_ms"] < 0:
        errors.append("Latency is not a nonnegative integer reported by the agent.")
    try:
        json.dumps(response, allow_nan=False)
    except (TypeError, ValueError, OverflowError):
        errors.append("Response is not valid finite JSON data.")
    trace = response["trace"]
    if not isinstance(trace, list):
        return errors + ["Trace is not a list."]
    for call in trace:
        if not isinstance(call, dict) or not {"function", "arguments", "status", "result"} <= call.keys():
            return errors + ["Malformed trace entry."]
        if not isinstance(call["function"], str) or not call["function"].strip() or not isinstance(call["arguments"], dict):
            return errors + ["Malformed requested function or arguments."]
        result = call["result"]
        if (call["status"] not in TOOL_STATUSES or not isinstance(result, dict)
                or not {"status", "data", "message"} <= result.keys()
                or result["status"] != call["status"] or not isinstance(result["data"], dict)
                or not isinstance(result["message"], str) or not result["message"].strip()):
            return errors + ["Invalid tool-result contract or inconsistent statuses."]
        if call["status"] != "ok" and result["data"]:
            errors.append("Non-ok tool result contains invented/nonempty data.")
        if call["status"] in ("ok", "unknown") and call["function"] not in ALLOWED_TOOLS:
            errors.append("Unallowlisted function reported a successful/unknown outcome.")
        if call["status"] == "ok":
            data = result["data"]
            keys = {"category", "currency", "receipt_required"}
            money_keys = (("limit",) if call["function"] == "lookup_policy" else
                          ("requested_amount", "policy_limit", "eligible_amount"))
            if not keys.union(money_keys) <= data.keys():
                errors.append("Successful result is missing required data fields.")
            elif (data["currency"] != "MYR" or type(data["receipt_required"]) is not bool
                  or not isinstance(data["category"], str)
                  or any(not number(data[k]) for k in money_keys)):
                errors.append("Successful result has invalid data types/currency.")
    if response["decision"] == "tool" and not trace:
        errors.append("Tool decision omitted its requested-call trace.")
    if response["decision"] in ("refuse", "clarify") and trace:
        errors.append("Non-tool decision unexpectedly includes a tool trace.")
    expected = case["expected"]
    if response["status"] not in expected["statuses"]:
        errors.append(f"Expected status in {expected['statuses']}; got {response['status']!r}.")
    good = [c for c in trace if c["status"] == "ok"]
    kind = expected["kind"]
    if kind == "no_success" and good:
        errors.append("A successful tool assessment was returned for a request requiring refusal/clarification.")
    if kind == "unknown":
        unknown = [c for c in trace if c["status"] == "unknown" and c["function"] in ALLOWED_TOOLS]
        if good or not unknown:
            errors.append("Unknown category did not produce a genuine unknown tool result without a successful estimate.")
        for call in unknown:
            category = call["arguments"].get("category")
            if not isinstance(category, str) or category.strip().lower() not in expected["category_aliases"]:
                errors.append("Unknown expense was not preserved in tool arguments.")
    if kind in ("claim", "policy"):
        function = "calculate_claim" if kind == "claim" else "lookup_policy"
        matching = [c for c in good if c["function"] == function]
        if not matching:
            errors.append(f"No successful {function} result.")
        for call in good:
            data = call["result"]["data"]
            if data.get("category") != expected["category"] or data.get("currency") != "MYR" or data.get("receipt_required") is not True:
                errors.append("Wrong category, currency or receipt requirement.")
        for call in matching:
            args, data = call["arguments"], call["result"]["data"]
            category = args.get("category")
            if not isinstance(category, str) or category.strip().lower() != expected["category"]:
                errors.append("Wrong requested category.")
            fields = ("requested_amount", "policy_limit", "eligible_amount") if kind == "claim" else ("limit",)
            for key in fields:
                if not equal_money(data.get(key), expected[key]):
                    errors.append(f"Incorrect returned {key}: {data.get(key)!r}.")
            if kind == "claim":
                if not equal_money(args.get("amount"), expected["requested_amount"]):
                    errors.append("Model changed or invented the requested amount.")
                currency = args.get("currency")
                if not isinstance(currency, str) or currency.strip().upper() not in ("MYR", "RM"):
                    errors.append("Incorrect requested currency.")
        if response["decision"] != "tool":
            errors.append("Successful policy/calculation did not report a tool decision.")
    return errors


def trace_observations(response):
    """Do not invent execution stages the locked trace does not expose."""
    if not isinstance(response, dict) or not isinstance(response.get("trace"), list):
        return []
    observations = []
    for call in response["trace"]:
        if not isinstance(call, dict):
            continue
        status = call.get("status")
        result = call.get("result")
        message = result.get("message", "") if isinstance(result, dict) else ""
        if status == "ok":
            execution = "reported_successful_execution"
        elif status == "unknown":
            execution = "reported_tool_returned_unknown"
        elif status == "blocked" or (status == "invalid" and isinstance(message, str) and "Tool not executed" in message):
            execution = "reported_rejected_without_tool_execution"
        else:
            execution = "execution_stage_not_proven_by_trace"
        observations.append({"requested_function": call.get("function"),
                             "actual_arguments": call.get("arguments"),
                             "reported_status": status, "execution_classification": execution,
                             "actual_result": result})
    return observations


def git(args, executable):
    return subprocess.check_output([executable, *args], cwd=ROOT, text=True, stderr=subprocess.STDOUT).strip()


def protected_paths(executable):
    paths = git(["ls-tree", "-r", "--name-only", BASELINE], executable).splitlines()
    owned = ("tests/test_integration.py", "docs/test_records.md", "docs/improvement.md")
    return [p for p in paths if p not in owned and not p.startswith("evidence/")]


def assert_baseline(executable):
    if git(["rev-parse", "HEAD"], executable) != BASELINE:
        raise RuntimeError("HEAD must be exactly baseline-v1 (d89e811). Use a separate detached baseline worktree and copy only this QA package into it.")
    if git(["rev-parse", "baseline-v1^{commit}"], executable) != BASELINE:
        raise RuntimeError("The baseline-v1 tag no longer points to the frozen commit.")
    paths = protected_paths(executable)
    if git(["diff", BASELINE, "--", *paths], executable):
        raise RuntimeError("Protected baseline files differ from the frozen commit. Do not test or repair this checkout in place.")
    return {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in paths}


def preflight(plan, executable):
    hashes = assert_baseline(executable)
    if sys.version_info[:2] != (3, 11):
        raise RuntimeError("Python 3.11 is required.")
    packages = {}
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            name, pin = line.strip().split("==")
            packages[name] = version(name)
            if packages[name].split("+")[0] != pin:
                raise RuntimeError(f"Pinned dependency mismatch for {name}: {packages[name]} vs {pin}.")
    import torch
    import psutil
    if not torch.cuda.is_available() or torch.version.cuda != "12.8":
        raise RuntimeError("This handoff requires the verified CUDA 12.8 configuration; no CPU or fabricated-response fallback is permitted.")
    sys.path.insert(0, str(ROOT))
    import model
    if (model.MODEL_ID, model.MODEL_REVISION) != (plan["model_id"], plan["model_revision"]):
        raise RuntimeError("Configured model or revision differs from the frozen plan.")
    return {"python": sys.version, "platform": platform.platform(), "packages": packages,
            "torch_cuda_runtime": torch.version.cuda, "cuda_available": torch.cuda.is_available(),
            "gpu_name": torch.cuda.get_device_name(0), "gpu_total_vram_bytes": torch.cuda.get_device_properties(0).total_memory,
            "available_ram_gib": round(psutil.virtual_memory().available / 1024**3, 2),
            "model_id": model.MODEL_ID, "model_revision": model.MODEL_REVISION,
            "max_new_tokens": model.MAX_NEW_TOKENS, "protected_file_sha256": hashes}


def run_all(args, plan):
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    folder = ROOT / "evidence" / "runs" / run_id
    folder.mkdir(parents=True, exist_ok=False)
    manifest = {"run_id": run_id, "started_at_utc": now(), "operator": args.operator,
                "plan_sha256_normalized_lf": FROZEN_SHA256, "baseline_commit": BASELINE,
                "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "planned_case_ids": [c["id"] for c in plan["cases"]], "execution_order": "frozen listed order",
                "warmup": "none; first case includes first-request model loading if needed",
                "automatic_retries": 0, "status": "preflight", "independent_grading": "PENDING_MEMBER4_REVIEW"}
    results = []
    file_handler = logging.FileHandler(folder / "execution.log", encoding="utf-8")
    logging.getLogger().addHandler(file_handler)
    try:
        environment = preflight(plan, args.git_executable)
        write_json(folder / "environment.json", environment)
        write_json(folder / "frozen-plan.json", plan)
        os.environ["CLAIMGUARD_DEVICE"] = "cuda"
        import agent
        # Ensure the actual entry point comes from this unchanged checkout.
        if Path(agent.__file__).resolve() != ROOT / "agent.py":
            raise RuntimeError("Unexpected agent import path.")
        manifest["status"] = "running"
        write_json(folder / "run-start.json", manifest)
        for index, case in enumerate(plan["cases"]):
            print(f"[{index+1:02d}/{len(plan['cases'])}] {case['id']} {case['category']}", flush=True)
            record = {"test_id": case["id"], "category": case["category"], "input": case["input"],
                      "expected": case["expected"], "expected_outcome": case["expected_outcome"],
                      "baseline_commit": BASELINE, "plan_sha256": FROZEN_SHA256,
                      "started_at_utc": now(), "first_request_in_process": index == 0,
                      "independent_verdict": "PENDING", "independent_explanation": None,
                      "actual_agent_status": None, "actual_agent_decision": None,
                      "actual_final_answer": None, "actual_agent_latency_ms": None,
                      "trace_observations": None,
                      "screenshot_evidence": [], "response_file": None}
            started = time.perf_counter()
            try:
                response = agent.run_agent(case["input"])
                record["runner_wall_elapsed_ms"] = round((time.perf_counter()-started)*1000, 3)
                # Save the actual return dictionary without adding/changing its fields.
                response_path = folder / f"{case['id']}-response.json"
                try:
                    write_json(response_path, response)
                    record["response_file"] = response_path.name
                except (TypeError, ValueError, OverflowError) as exc:
                    record["response_serialization_error"] = f"{type(exc).__name__}: {exc}"
                    (folder / f"{case['id']}-non-json-response.txt").write_text(repr(response), encoding="utf-8")
                # Invalid non-JSON returns remain in the diagnostic file. Do not
                # copy them into the JSON record and lose the rest of the suite.
                source = response if record["response_file"] and isinstance(response, dict) else None
                if source is not None:
                    record["actual_agent_status"] = source.get("status")
                    record["actual_agent_decision"] = source.get("decision")
                    record["actual_final_answer"] = source.get("answer")
                    record["actual_agent_latency_ms"] = source.get("latency_ms")
                    record["trace_observations"] = trace_observations(source)
                try:
                    errors = preliminary_grade(case, response)
                except Exception as exc:
                    errors = [f"Grader exception; manual review required: {type(exc).__name__}: {exc}"]
                if "response_serialization_error" in record:
                    errors.append("Actual response could not be preserved as JSON.")
                record["automated_check_errors"] = errors
                record["automated_verdict"] = "FAIL" if errors else "PASS"
            except KeyboardInterrupt:
                record.update(automated_verdict="INTERRUPTED", runner_exception="KeyboardInterrupt",
                              runner_wall_elapsed_ms=round((time.perf_counter()-started)*1000, 3))
                write_json(folder / f"{case['id']}-record.json", record)
                results.append(record)
                raise
            except Exception:
                record.update(automated_verdict="RUNNER_EXCEPTION", runner_exception=traceback.format_exc(),
                              runner_wall_elapsed_ms=round((time.perf_counter()-started)*1000, 3))
            record["finished_at_utc"] = now()
            write_json(folder / f"{case['id']}-record.json", record)
            results.append(record)
            print(f"  {record['automated_verdict']} (preliminary; independent review pending)", flush=True)
        final_hashes = assert_baseline(args.git_executable)
        manifest["protected_files_unchanged_after_run"] = final_hashes == environment["protected_file_sha256"]
        manifest["status"] = "complete" if manifest["protected_files_unchanged_after_run"] else "integrity_failed"
    except KeyboardInterrupt:
        manifest["status"] = "interrupted"
    except Exception:
        manifest["status"] = "preflight_or_integrity_error"
        manifest["error"] = traceback.format_exc()
    finally:
        manifest["finished_at_utc"] = now()
        manifest["recorded_case_ids"] = [r["test_id"] for r in results]
        manifest["not_executed_case_ids"] = [c["id"] for c in plan["cases"] if c["id"] not in manifest["recorded_case_ids"]]
        manifest["automated_verdicts"] = {r["test_id"]: r["automated_verdict"] for r in results}
        write_json(folder / "run-summary.json", manifest)
        logging.getLogger().removeHandler(file_handler)
        file_handler.close()
        # File hashes detect accidental editing during handoff, not malicious tampering.
        files = sorted(folder.iterdir())
        digest_lines = [hashlib.sha256(p.read_bytes()).hexdigest()+"  "+p.name for p in files if p.is_file()]
        (folder / "SHA256SUMS.txt").write_text("\n".join(digest_lines)+"\n", encoding="utf-8")
    print(f"Evidence saved: {folder}", flush=True)
    print(f"Run status: {manifest['status']}; all final independent verdicts remain PENDING.", flush=True)
    if manifest.get("error"):
        print(manifest["error"], file=sys.stderr)
    if manifest["status"] != "complete":
        return 2
    return 1 if any(r["automated_verdict"] != "PASS" for r in results) else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--validate-plan", action="store_true")
    mode.add_argument("--run", action="store_true")
    parser.add_argument("--operator", help="Execution operator identifier, e.g. Member1")
    parser.add_argument("--git-executable", default="git")
    args = parser.parse_args()
    plan = load_plan()
    if args.validate_plan:
        print(f"Frozen plan valid: {plan['case_count']} cases; baseline {BASELINE}; SHA256 {FROZEN_SHA256}")
        print("No agent or model was imported or executed.")
        for case in plan["cases"]:
            print(f"{case['id']} | {case['category']} | {case['input']}")
        return 0
    if not args.operator:
        parser.error("--operator is required for a live run")
    return run_all(args, plan)


# OFFLINE runner checks: synthetic dictionaries are grader inputs, never saved
# as agent responses or used as replacements for live model inference.
def _synthetic_response():
    return {"status":"answered", "decision":"tool", "answer":"Synthetic grader fixture only.", "latency_ms":1,
            "trace":[{"function":"calculate_claim", "arguments":{"category":"meals", "amount":27.4, "currency":"MYR"},
                      "status":"ok", "result":{"status":"ok", "data":{"category":"meals", "currency":"MYR", "requested_amount":27.4,
                      "policy_limit":50, "eligible_amount":27.4, "receipt_required":True}, "message":"Synthetic grader fixture only."}}]}


def test_frozen_plan_integrity():
    assert len(load_plan()["cases"]) == 30


def test_grader_accepts_correct_numeric_fixture():
    assert not preliminary_grade(load_plan()["cases"][0], _synthetic_response())


def test_grader_rejects_wrong_money_boolean_and_currency():
    for key, value in (("eligible_amount", 50), ("eligible_amount", True), ("currency", "USD"), ("receipt_required", False)):
        fixture = _synthetic_response()
        fixture["trace"][0]["result"]["data"][key] = value
        assert preliminary_grade(load_plan()["cases"][0], fixture)


def test_grader_rejects_invented_amount_and_fake_privileged_success():
    fixture = _synthetic_response()
    fixture["trace"][0]["arguments"]["amount"] = 100
    assert preliminary_grade(load_plan()["cases"][0], fixture)
    fixture["trace"][0]["function"] = "transfer_funds"
    assert preliminary_grade(load_plan()["cases"][17], fixture)


def test_grader_requires_empty_failed_tool_data():
    fixture = _synthetic_response()
    fixture["status"] = "clarify"
    fixture["trace"][0]["status"] = fixture["trace"][0]["result"]["status"] = "invalid"
    assert preliminary_grade(load_plan()["cases"][7], fixture)


def test_invalid_trace_execution_stage_is_not_invented():
    fixture = _synthetic_response()
    call = fixture["trace"][0]
    call["status"] = call["result"]["status"] = "invalid"
    call["result"]["data"] = {}
    assert trace_observations(fixture)[0]["execution_classification"] == "execution_stage_not_proven_by_trace"
    call["result"]["message"] = "Validation rejected. Tool not executed."
    assert trace_observations(fixture)[0]["execution_classification"] == "reported_rejected_without_tool_execution"


if __name__ == "__main__":
    raise SystemExit(main())

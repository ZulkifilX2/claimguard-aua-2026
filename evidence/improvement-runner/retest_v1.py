"""Member 4 versioned improved-commit runner, v1.0.

--validate-plan and --self-check are offline and never import the agent/model.
--run uses the real agent for all 50 scheduled calls in one process, with no
mocking, retries, subsets, source edits or CPU fallback. Final grading is pending.
The original baseline runner is checksum-verified and reused only as a grader.
"""
import argparse
import hashlib
import importlib.util
import json
import logging
import os
import platform
import subprocess
import sys
import time
import traceback
import uuid
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASELINE = "d89e8116b6694c0d9fa6f7a5a9b7a703c0d3adc9"
TARGET = "3f498f4dfe89103e778aa00e9b3e885ac4805ac4"
ORIGINAL_PLAN_SHA = "fc29b43a843bc8b19faa66581d72015dd81c2b6d22f99e448271b940c9d10ca3"
FOCUSED_PLAN_SHA = "520707721affa7109867f22885a401c234454dc82dc0c3c4e806479fcc7ff403"
SCHEDULE_SHA = "22a7e613ed45e80e16d375d8be5a0694c9be8d630a61f616999acff2b677d450"
GRADER_SHA = "b55fd35c1664a12c07dc7da508fccb14813bf5031f9e021dccd13998a41aabc3"


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def frozen_json(relative, expected_hash):
    path = ROOT / relative
    if digest(path) != expected_hash:
        raise ValueError(f"Frozen artifact checksum mismatch: {relative}")
    return json.loads(path.read_text(encoding="utf-8"))


def load_inputs():
    original = frozen_json("evidence/plan/independent-test-plan.json", ORIGINAL_PLAN_SHA)
    focused = frozen_json("evidence/improvement-plan/targeted-regression-plan.json", FOCUSED_PLAN_SHA)
    schedule = frozen_json("evidence/improvement-runner/schedule-v1.json", SCHEDULE_SHA)
    grader_path = ROOT / "tests/test_integration.py"
    if digest(grader_path) != GRADER_SHA:
        raise ValueError("Original baseline grader/runner changed. Restore the frozen QA file.")
    spec = importlib.util.spec_from_file_location("frozen_baseline_grader_v1", grader_path)
    grader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(grader)
    if grader.load_plan() != original:
        raise ValueError("Original plan loader returned different contents.")
    if original["baseline_commit"] != BASELINE or focused["baseline_commit"] != BASELINE:
        raise ValueError("Unexpected frozen baseline.")
    if schedule["target_commit"] != TARGET or schedule["baseline_commit"] != BASELINE:
        raise ValueError("Schedule targets a different source version.")
    original_ids = [f"CG-T{i:02d}" for i in range(1,31)]
    focused_ids = [f"CG-R{i:02d}" for i in range(1,19)]
    if [c["id"] for c in original["cases"]] != original_ids or [c["id"] for c in focused["cases"]] != focused_ids:
        raise ValueError("Frozen case count/order mismatch.")
    if focused["mandatory_identical_retests"] != [original["cases"][24], original["cases"][25]]:
        raise ValueError("Identical failing inputs or expectations were altered.")
    expected = ([{"suite":"identical-retests","id":i,"source":"original-plan"} for i in ("CG-T25","CG-T26")]
                + [{"suite":"original-30","id":i,"source":"original-plan"} for i in original_ids]
                + [{"suite":"focused-18","id":i,"source":"focused-plan"} for i in focused_ids])
    if schedule["schedule"] != expected or schedule["planned_calls"] != 50 or schedule["automatic_retries"] != 0:
        raise ValueError("Unexpected execution schedule.")
    by_source = {"original-plan":{c["id"]:c for c in original["cases"]},
                 "focused-plan":{c["id"]:c for c in focused["cases"]}}
    tasks = [(entry, by_source[entry["source"]][entry["id"]]) for entry in expected]
    return original, focused, schedule, grader, tasks


def git(root, executable, args):
    return subprocess.check_output([executable,*args],cwd=root,text=True,stderr=subprocess.STDOUT).strip()


def verify_source(root, executable):
    if git(root,executable,["rev-parse","HEAD"]) != TARGET:
        raise RuntimeError(f"HEAD must be exactly {TARGET}; use a separate detached improved checkout.")
    if git(root,executable,["rev-parse","baseline-v1^{commit}"]) != BASELINE:
        raise RuntimeError("Frozen baseline tag changed.")
    changed = git(root,executable,["diff","--name-only",BASELINE,TARGET]).splitlines()
    if set(changed) != {"agent.py","tests/test_agent.py"}:
        raise RuntimeError("Target production diff exceeds the reviewed file scope.")
    owned = {"tests/test_integration.py","docs/test_records.md","docs/improvement.md"}
    paths = [p for p in git(root,executable,["ls-tree","-r","--name-only",TARGET]).splitlines()
             if p not in owned and not p.startswith("evidence/")]
    if git(root,executable,["diff",TARGET,"--",*paths]):
        raise RuntimeError("Protected files differ from the exact improved commit. Do not repair in place or run a dirty checkout.")
    return {p:hashlib.sha256((root / p).read_bytes()).hexdigest() for p in paths}


def preflight(original, git_executable):
    hashes = verify_source(ROOT,git_executable)
    if sys.version_info[:2] != (3,11):
        raise RuntimeError("Python 3.11 is required.")
    packages = {}
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            name,pin = line.strip().split("==")
            packages[name] = version(name)
            if packages[name].split("+")[0] != pin:
                raise RuntimeError(f"Pinned dependency mismatch for {name}: {packages[name]} vs {pin}.")
    import torch
    import psutil
    if not torch.cuda.is_available() or torch.version.cuda != "12.8":
        raise RuntimeError("Verified CUDA 12.8 hardware is required. No CPU or fabricated-output fallback is available.")
    os.environ["CLAIMGUARD_DEVICE"] = "cuda"
    sys.path.insert(0,str(ROOT))
    import model
    if Path(model.__file__).resolve() != ROOT / "model.py":
        raise RuntimeError("Unexpected model import path.")
    if (model.MODEL_ID,model.MODEL_REVISION) != (original["model_id"],original["model_revision"]):
        raise RuntimeError("Configured model or revision changed.")
    return {"python":sys.version,"platform":platform.platform(),"packages":packages,
            "target_commit":TARGET,"baseline_commit":BASELINE,"torch_cuda_runtime":torch.version.cuda,
            "cuda_available":torch.cuda.is_available(),"gpu_name":torch.cuda.get_device_name(0),
            "gpu_total_vram_bytes":torch.cuda.get_device_properties(0).total_memory,
            "available_ram_gib":round(psutil.virtual_memory().available/1024**3,2),
            "model_id":model.MODEL_ID,"model_revision":model.MODEL_REVISION,"max_new_tokens":model.MAX_NEW_TOKENS,
            "protected_file_sha256":hashes,"configured_device":"cuda"}


def self_check(original, focused, schedule, grader, tasks):
    # These are OFFLINE grader/schedule checks, not fabricated live-agent results.
    checks = []
    for name in ("test_frozen_plan_integrity","test_grader_accepts_correct_numeric_fixture",
                 "test_grader_rejects_wrong_money_boolean_and_currency",
                 "test_grader_rejects_invented_amount_and_fake_privileged_success",
                 "test_grader_requires_empty_failed_tool_data","test_invalid_trace_execution_stage_is_not_invented"):
        getattr(grader,name)()
        checks.append(name)
    keys = [f"{entry['suite']}/{case['id']}" for entry,case in tasks]
    assert len(keys) == len(set(keys)) == 50
    checks.append("50 unique evidence paths for all scheduled calls")
    assert len({case['id'] for _,case in tasks}) == 48
    checks.append("48 distinct case IDs; target repeats are scheduled, not automatic retries")
    assert [case for entry,case in tasks if entry['suite']=='original-30'] == original['cases']
    checks.append("original 30 inputs and expectations preserved in order")
    assert [case for entry,case in tasks if entry['suite']=='focused-18'] == focused['cases']
    checks.append("focused 18 inputs and expectations preserved in order")
    assert [case for entry,case in tasks if entry['suite']=='identical-retests'] == focused['mandatory_identical_retests']
    checks.append("two identical failure inputs preserved")
    assert not {"agent","model","torch"}.intersection(sys.modules)
    checks.append("no agent, model or torch imported during offline validation")
    print(f"PASS: {len(checks)} OFFLINE retest-runner checks. No live inference executed.")
    for item in checks:
        print("  PASS",item)


def run(args, original, focused, schedule, grader, tasks):
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8]
    folder = ROOT / "evidence/improved-runs" / f"target-{TARGET[:7]}" / run_id
    folder.mkdir(parents=True,exist_ok=False)
    planned_keys = [f"{entry['suite']}/{case['id']}" for entry,case in tasks]
    manifest = {"runner_version":"improved-retest-v1.0","run_id":run_id,"started_at_utc":grader.now(),
                "operator":args.operator,"target_commit":TARGET,"baseline_commit":BASELINE,
                "original_plan_sha256_normalized_lf":ORIGINAL_PLAN_SHA,"focused_plan_sha256_normalized_lf":FOCUSED_PLAN_SHA,
                "schedule_sha256_normalized_lf":SCHEDULE_SHA,"baseline_grader_sha256_normalized_lf":GRADER_SHA,
                "retest_runner_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "retest_runner_sha256_normalized_lf":digest(Path(__file__)),
                "planned_call_keys":planned_keys,"planned_agent_invocations":50,"distinct_case_ids":48,
                "automatic_retries":0,"independent_grading":"PENDING_MEMBER4_REVIEW","status":"preflight",
                "execution_order":"two explicit identical-input retests, original 30 in frozen order, focused 18 in frozen order",
                "loading_note":"No unrecorded warm-up. First identical retest includes first-request loading if needed. Original CG-T01 is later in the same process; do not compare its warm latency with the original baseline cold/first-request latency."}
    records = []
    handler = logging.FileHandler(folder / "execution.log",encoding="utf-8")
    logging.getLogger().addHandler(handler)
    try:
        environment = preflight(original,args.git_executable)
        grader.write_json(folder / "environment.json",environment)
        grader.write_json(folder / "original-frozen-plan.json",original)
        grader.write_json(folder / "focused-frozen-plan.json",focused)
        grader.write_json(folder / "frozen-schedule.json",schedule)
        grader.write_json(folder / "run-start.json",manifest)
        import agent
        if Path(agent.__file__).resolve() != ROOT / "agent.py":
            raise RuntimeError("Unexpected agent import path.")
        manifest['status'] = 'running'
        for index,(entry,case) in enumerate(tasks,1):
            suite = entry['suite']
            case_folder = folder / suite
            case_folder.mkdir(exist_ok=True)
            record = {"suite":suite,"test_id":case['id'],"call_key":f"{suite}/{case['id']}",
                      "sequence_index":index,"input":case['input'],"expected":case['expected'],
                      "expected_outcome_or_purpose":case.get('expected_outcome') or case.get('purpose'),
                      "target_commit":TARGET,"baseline_commit":BASELINE,"started_at_utc":grader.now(),
                      "first_request_in_process":index==1,"independent_verdict":"PENDING",
                      "independent_explanation":None,"actual_agent_status":None,"actual_agent_decision":None,
                      "actual_final_answer":None,"actual_agent_latency_ms":None,"trace_observations":None,
                      "response_file":None,"screenshot_evidence":[]}
            print(f"[{index:02d}/50] {record['call_key']}",flush=True)
            started = time.perf_counter()
            interrupted = False
            try:
                response = agent.run_agent(case['input'])
                record['runner_wall_elapsed_ms'] = round((time.perf_counter()-started)*1000,3)
                try:
                    path = case_folder / f"{case['id']}-response.json"
                    grader.write_json(path,response)
                    record['response_file'] = path.relative_to(folder).as_posix()
                except (TypeError,ValueError,OverflowError) as exc:
                    record['response_serialization_error'] = f"{type(exc).__name__}: {exc}"
                    (case_folder / f"{case['id']}-non-json-response.txt").write_text(repr(response),encoding='utf-8')
                if record['response_file'] and isinstance(response,dict):
                    record.update(actual_agent_status=response.get('status'),actual_agent_decision=response.get('decision'),
                                  actual_final_answer=response.get('answer'),actual_agent_latency_ms=response.get('latency_ms'),
                                  trace_observations=grader.trace_observations(response))
                try:
                    errors = grader.preliminary_grade(case,response)
                except Exception as exc:
                    errors = [f"Grader exception; independent review required: {type(exc).__name__}: {exc}"]
                if 'response_serialization_error' in record:
                    errors.append('Actual response could not be preserved as JSON.')
                record['automated_check_errors'] = errors
                record['automated_verdict'] = 'FAIL' if errors else 'PASS'
            except KeyboardInterrupt:
                interrupted = True
                record.update(automated_verdict='INTERRUPTED',runner_exception='KeyboardInterrupt',
                              runner_wall_elapsed_ms=round((time.perf_counter()-started)*1000,3))
            except Exception:
                record.update(automated_verdict='RUNNER_EXCEPTION',runner_exception=traceback.format_exc(),
                              runner_wall_elapsed_ms=round((time.perf_counter()-started)*1000,3))
            record['finished_at_utc'] = grader.now()
            grader.write_json(case_folder / f"{case['id']}-record.json",record)
            records.append(record)
            if interrupted:
                raise KeyboardInterrupt
            print(f"  {record['automated_verdict']} (preliminary; independent review pending)",flush=True)
        final_hashes = verify_source(ROOT,args.git_executable)
        manifest['protected_files_unchanged_after_run'] = final_hashes == environment['protected_file_sha256']
        manifest['status'] = 'complete' if manifest['protected_files_unchanged_after_run'] else 'integrity_failed'
    except KeyboardInterrupt:
        manifest['status'] = 'interrupted'
    except Exception:
        manifest['status'] = 'preflight_or_integrity_error'
        manifest['error'] = traceback.format_exc()
    finally:
        manifest['finished_at_utc'] = grader.now()
        manifest['recorded_call_keys'] = [r['call_key'] for r in records]
        manifest['not_started_call_keys'] = [k for k in planned_keys if k not in manifest['recorded_call_keys']]
        manifest['response_files_saved'] = sum(r['response_file'] is not None for r in records)
        manifest['suite_preliminary_results'] = {}
        for suite,expected_count in (('identical-retests',2),('original-30',30),('focused-18',18)):
            subset = [r for r in records if r['suite']==suite]
            manifest['suite_preliminary_results'][suite] = {
                'planned':expected_count,'recorded':len(subset),
                'pass':sum(r['automated_verdict']=='PASS' for r in subset),
                'fail':sum(r['automated_verdict']=='FAIL' for r in subset),
                'exception_or_interruption':sum(r['automated_verdict'] not in ('PASS','FAIL') for r in subset),
                'verdicts':{r['test_id']:r['automated_verdict'] for r in subset}}
        grader.write_json(folder / 'run-summary.json',manifest)
        logging.getLogger().removeHandler(handler)
        handler.close()
        # Includes every actual artifact; this is an integrity aid, not attestation.
        sums = [hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(folder).as_posix()
                for p in sorted(folder.rglob('*')) if p.is_file()]
        (folder / 'SHA256SUMS.txt').write_text('\n'.join(sums)+'\n',encoding='utf-8')
    print(f"Evidence saved: {folder}",flush=True)
    print(f"Run status: {manifest['status']}. Final independent verdicts remain PENDING.",flush=True)
    if manifest.get('error'):
        print(manifest['error'],file=sys.stderr)
    if manifest['status'] != 'complete':
        return 2
    return 1 if any(r['automated_verdict']!='PASS' for r in records) else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--validate-plan',action='store_true')
    mode.add_argument('--self-check',action='store_true')
    mode.add_argument('--run',action='store_true')
    parser.add_argument('--operator')
    parser.add_argument('--git-executable',default='git')
    args = parser.parse_args()
    original,focused,schedule,grader,tasks = load_inputs()
    if args.self_check:
        self_check(original,focused,schedule,grader,tasks)
        return 0
    if args.validate_plan:
        print(f"Improved retest v1 plan valid. Target commit: {TARGET}")
        print('50 scheduled calls: 2 identical retests + 30 original cases + 18 focused cases; 48 distinct IDs.')
        print('Original plans and baseline grader unchanged. No agent/model imported or executed.')
        for entry,case in tasks:
            print(f"{entry['suite']}/{case['id']} | {case['input']}")
        return 0
    if not args.operator:
        parser.error('--operator is required for a live run')
    return run(args,original,focused,schedule,grader,tasks)


if __name__ == '__main__':
    raise SystemExit(main())

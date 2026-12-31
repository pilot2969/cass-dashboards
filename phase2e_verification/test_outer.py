#!/usr/bin/env python3
"""Phase 2E prerequisite R03 — the outer verdict.

Phase 2D's run mode returned the operational code of run A alone: run A clean with run B
and the isolation probe failing still exited 0 (P2D-R03). outer_decision() now requires
all of: probe blocked, run A clean and gated, run B clean and gated, digests equal.

Part 1 exercises the decision function on the reported combinations.
Part 2 drives the REAL process: `replay3.py run --inject-b=build_leg_g.py` breaks run B
only, and the process exit code must be nonzero.
"""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "phase2d_verification"))
import replay3 as R

OK_RUN = {"exit_code": 0, "outputs_digest": "aaa",
          "gates": [{"gate": "reconcile_predictions.py --check", "rc": 0},
                    {"gate": "verify_prod.js --mode=prepush", "rc": 0}]}
OK_PROBE = {"all_blocked": True, "result": {}}
BAD_PROBE = {"all_blocked": False, "result": {"network": "NOT BLOCKED"}}
BAD_RUN = {"exit_code": 4, "outputs_digest": "bbb",
           "gates": [{"gate": "reconcile_predictions.py --check", "rc": 0},
                     {"gate": "verify_prod.js --mode=prepush", "rc": 0}]}
GATE_FAIL_RUN = {"exit_code": 7, "outputs_digest": "aaa",
                 "gates": [{"gate": "verify_prod.js --mode=prepush", "rc": 1}]}
DIFF_RUN = {"exit_code": 0, "outputs_digest": "zzz",
            "gates": [{"gate": "verify_prod.js --mode=prepush", "rc": 0}]}

cases = {
    "all_pass": (OK_PROBE, OK_RUN, OK_RUN, 0),
    "reported_r03_run_a_ok_run_b_and_probe_fail": (BAD_PROBE, OK_RUN, BAD_RUN, 8),
    "run_a_ok_run_b_fails": (OK_PROBE, OK_RUN, BAD_RUN, 4),
    "run_a_ok_run_b_ok_probe_fails": (OK_PROBE, OK_RUN, OK_RUN, 8) if False else (BAD_PROBE, OK_RUN, OK_RUN, 8),
    "gates_fail_in_run_b": (OK_PROBE, OK_RUN, GATE_FAIL_RUN, 7),
    "outputs_differ": (OK_PROBE, OK_RUN, DIFF_RUN, 9),
}
out = {"decision_cases": {}}
for name, (pr, a, b, expected) in cases.items():
    d = R.outer_decision(pr, a, b)
    out["decision_cases"][name] = {"exit_code": d["exit_code"], "expected": expected,
                                   "as_expected": d["exit_code"] == expected,
                                   "failed_checks": d["failed_checks"]}

# Part 2 — the real process, run B broken by injection, probe and run A untouched
p = subprocess.run(
    [sys.executable, os.path.join(os.path.dirname(HERE), "phase2d_verification", "replay3.py"),
     "run", "--inject-b=build_leg_g.py", "--tag=fixture-b-fail"],
    capture_output=True, text=True, timeout=3000)
try:
    rec = json.load(open(os.path.join(os.path.dirname(HERE), "phase2d_verification",
                                      "replay_v3_run_fixture-b-fail.json")))
    summary = {"process_exit_code": p.returncode, "run_a_exit": rec["run_a"]["exit_code"],
               "run_b_exit": rec["run_b"]["exit_code"],
               "failed_checks": rec["outer"]["failed_checks"],
               "as_expected": p.returncode != 0 and rec["run_a"]["exit_code"] == 0
               and rec["run_b"]["exit_code"] != 0}
except Exception as e:
    summary = {"process_exit_code": p.returncode, "error": str(e)[:300],
               "stderr": (p.stderr or "")[-400:], "as_expected": False}
out["process_fixture_run_b_fails"] = summary

out["as_expected"] = (all(c["as_expected"] for c in out["decision_cases"].values())
                      and summary.get("as_expected"))
out["exit_code"] = 0 if out["as_expected"] else 1
json.dump(out, open(os.path.join(HERE, "test_outer.json"), "w"), indent=1)
print(json.dumps(out, indent=1)[:2000])
sys.exit(out["exit_code"])

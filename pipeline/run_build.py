#!/usr/bin/env python3
"""CASS-PIPE-001 Phase 2D — the build, through one authorized writer.

  python3 pipeline/run_build.py [--dir=REPO] [--no-promote] [--gates] [--record=PATH]

Steps, each run in-process under the writer's fence, in this order:
  the seven builders → step_export_data.py → step_promote_page.py

--no-promote leaves the promote step out (used by the prerequisite test that needs an
operational gate FAIL to propagate through the real command entry point).

Exit codes: 0 clean · 10 fence held · 11 unauthorized write · 12 undeclared
modification/deletion · 13 declared output missing · 4 a step failed · 7 a gate failed.
"""
import json, os, runpy, sys

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import authorized_writer as AW

BUILDERS = ["build_leg2.py", "build_m_flow.py", "build_debt_service.py", "build_housing.py",
            "build_relief.py", "build_leg_g.py", "build_flow_panel.py"]
EXPORT = "pipeline/step_export_data.py"
PROMOTE = "pipeline/step_promote_page.py"


def run_script(path, argv=None):
    """Run a step script in the writer's STAGING tree (cwd = staging root)."""
    sys.argv = [path] + (argv or [])
    runpy.run_path(path, run_name="__main__")
    return 0


def build(root, promote=True, gates=False, record_path=None, writer=None, run_id=None):
    root = os.path.abspath(root)
    w = writer or AW.Writer(root, os.path.join(root, "pipeline", "outputs_manifest.json"),
                            run_id=run_id)
    try:
        w.acquire()
    except AW.FenceHeld as e:
        return AW.EXIT_FENCE, {"fence_refused": str(e)}

    rc = 0
    here = os.getcwd()
    try:
        os.makedirs(w.work, exist_ok=True)
        os.chdir(w.work)
        for b in BUILDERS:
            w.run_step(b, lambda b=b: run_script(os.path.join(w.work, b)))
        w.run_step("step_export_data.py", lambda: run_script(os.path.join(w.work, EXPORT)))
        if promote:
            w.run_step("step_promote_page.py", lambda: run_script(os.path.join(w.work, PROMOTE)))
    except AW.TokenLost as e:
        w.record["violations"].append({"kind": "token-lost", "error": str(e)[:200]})
        w.lost = True
        rc = AW.EXIT_TOKEN_LOST
    except BaseException as e:  # a failed step is recorded, not hidden
        w.record["violations"].append({"kind": "step-failed", "error": repr(e)[:300]})
        rc = 4
    finally:
        os.chdir(here)
    code = w.finalise(rc)
    w.record["gates"] = []
    if gates:
        g = []
        import subprocess
        r = subprocess.run([sys.executable, os.path.join(root, "reconcile_predictions.py"), "--check"],
                           cwd=root, capture_output=True, text=True)
        g.append({"gate": "reconcile_predictions.py --check", "rc": r.returncode})
        vp = subprocess.run(["node", "verify_prod.js", "--mode=prepush", "--dir=" + root,
                             "--auth-record=" + os.path.join(root, "eligibility_authorization.json")],
                            cwd=root, capture_output=True, text=True)
        lines = (vp.stdout or "").splitlines()
        g.append({"gate": "verify_prod.js --mode=prepush", "rc": vp.returncode,
                  "summary": next((l.strip() for l in reversed(lines) if l.strip().startswith("prepush:")), ""),
                  "fails": [l.strip() for l in lines if l.strip().startswith("[FAIL]")]})
        w.record["gates"] = g
        if any(x["rc"] != 0 for x in g) and code == 0:
            code = 7
        w.record["exit_code"] = code
    w.release()
    w.record["fenced_released"] = not w.fenced
    if record_path:
        json.dump(w.record, open(record_path, "w"), indent=1)
    return code, w.record


def main():
    a = sys.argv[1:]
    root = next((x.split("=", 1)[1] for x in a if x.startswith("--dir=")), os.path.dirname(HERE))
    rec = next((x.split("=", 1)[1] for x in a if x.startswith("--record=")), None)
    code, record = build(root, promote="--no-promote" not in a, gates="--gates" in a,
                         record_path=rec)
    print(json.dumps({k: record.get(k) for k in ("run_id", "exit_code", "violations",
                                                 "missing_declared", "fence_takeovers")}, indent=1)[:1200])
    return code


if __name__ == "__main__":
    sys.exit(main())

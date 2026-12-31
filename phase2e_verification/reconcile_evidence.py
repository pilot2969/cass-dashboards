#!/usr/bin/env python3
"""Phase 2E — reconcile every declared output and every applicable gate assertion.

Reads the Phase 2E replay evidence (replay_v3_run_20261231T-2d-v1.json) and the manifest
of the exported tree, and reports:

  * every declared output in pipeline/outputs_manifest.json: owner, generated or hand,
    sha256 of the committed output, whether it changed from the pinned revision, and
    whether the legacy path produced the same bytes (joined from legacy_equivalence.json);
  * every assertion of every applicable gate, by name and status — PASS, WARN, FAIL — with
    the warnings listed, not counted away.

Nothing is filtered: a FAIL or WARN appears in the table.
"""
import json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPLAY = os.path.join(os.path.dirname(HERE), "phase2d_verification",
                      "replay_v3_run_20261231T-2d-v1.json")
rep = json.load(open(REPLAY))
r1 = rep["run_a"]
repo = r1["sandbox"]
out = {"replay": REPLAY, "sandbox": repo, "exit_code": 0}

rows = []
legacy = {}
lp = os.path.join(HERE, "legacy_equivalence.json")
if os.path.exists(lp):
    for row in json.load(open(lp))["equivalence"]:
        legacy[row["path"]] = row
for o in r1["declared_outputs"]:
    rel = o["path"]
    rec = r1["outputs"].get(rel, {})
    rows.append({
        "path": rel, "owner": o["owner"], "generated": o["generated"],
        "required": o["required"],
        "sha256": rec.get("sha256"),
        "bytes": rec.get("bytes"),
        "changed_from_pinned_revision": rec.get("changed_from_head"),
        "legacy_identical": legacy.get(rel, {}).get("identical"),
    })
out["declared_outputs"] = rows
out["declared_count"] = len(rows)
out["generated_count"] = sum(1 for r in rows if r["generated"])
out["missing_required"] = r1.get("outputs_missing")
out["unexpected"] = r1.get("outputs_unexpected")
out["ownership_violations"] = r1.get("ownership_violations")

# --- full assertion inventory of the applicable gates -------------------------------
line_re = re.compile(r"^\[(PASS|WARN|FAIL)\]\s+(\S+)\s*(.*)$")
assertions = []
gates = []
r = subprocess.run([sys.executable, "reconcile_predictions.py", "--check"], cwd=repo,
                   capture_output=True, text=True)
gates.append({"gate": "reconcile_predictions.py --check", "rc": r.returncode,
              "output": (r.stdout or "").strip()[-400:]})
vp = subprocess.run(["node", "verify_prod.js", "--mode=prepush", "--dir=" + repo,
                     "--auth-record=" + os.path.join(repo, "eligibility_authorization.json")],
                    cwd=repo, capture_output=True, text=True, timeout=900)
for ln in (vp.stdout or "").splitlines():
    m = line_re.match(ln.strip())
    if m:
        assertions.append({"status": m.group(1), "name": m.group(2), "detail": m.group(3).strip()[:200]})
summary = next((l.strip() for l in reversed((vp.stdout or "").splitlines())
                if l.strip().startswith("prepush:")), "")
gates.append({"gate": "verify_prod.js --mode=prepush", "rc": vp.returncode, "summary": summary,
              "assertions_total": len(assertions),
              "pass": sum(1 for a in assertions if a["status"] == "PASS"),
              "warn": sum(1 for a in assertions if a["status"] == "WARN"),
              "fail": sum(1 for a in assertions if a["status"] == "FAIL")})
out["gates"] = gates
out["assertions"] = assertions
out["warnings"] = [a for a in assertions if a["status"] == "WARN"]
out["failures"] = [a for a in assertions if a["status"] == "FAIL"]
out["as_expected"] = (not out["missing_required"] and not out["unexpected"]
                      and not out["ownership_violations"] and vp.returncode == 0
                      and all(not r["generated"] or r["sha256"] for r in rows))
out["exit_code"] = 0 if out["as_expected"] else 1
json.dump(out, open(os.path.join(HERE, "outputs_and_assertions.json"), "w"), indent=1)
print(json.dumps({k: out[k] for k in ("declared_count", "generated_count", "missing_required",
                                      "unexpected", "ownership_violations", "gates",
                                      "warnings", "failures", "as_expected", "exit_code")},
                 indent=1)[:2500])
sys.exit(out["exit_code"])

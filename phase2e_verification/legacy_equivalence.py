#!/usr/bin/env python3
"""Phase 2E — controlled legacy-versus-new pipeline equivalence, identical pinned inputs.

LEGACY PATH. The derivation steps embedded in sync_data.sh at LEGACY_REVISION — the last
revision before Phase 2D integration, which is the pipeline that builds the live board
today: the D-01 heredoc (seven builders as subprocesses, then the data-layer export), the
D-04 promotion heredoc, and scrub_internal_keys.py. Executed in an isolated sandbox on the
SAME pinned bundle (20261231T-2d-v1) with the same frozen clock, the same path rewrites
and the same inputs the new pipeline reads. The legacy path legitimately uses subprocesses,
so the legacy guard blocks the network and out-of-sandbox access but not subprocess.

NEW PATH. pipeline/run_build.py (one authorized writer, staged, token checked at commit)
from the pinned 2E revision, run again in the same driver so both paths see identical
inputs (the new run's record is part of this output).

Equivalence is reported per declared output, from the authoritative manifest: identical
digest, or differs with the file named. Nothing is normalised away.
"""
import hashlib, json, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPLAY_DIR = os.path.join(os.path.dirname(HERE), "phase2d_verification")
sys.path.insert(0, REPLAY_DIR)
import replay3 as R

LEGACY_REVISION = "0a29938f"          # last revision before Phase 2D integration
BUNDLE = R.BUNDLE
PIN = R.BUNDLE_DIGEST
SANDBOX = "/tmp/cass-2e-legacy"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def export_rev(rev, dest):
    os.makedirs(dest)
    p = subprocess.run("git archive %s | tar -x -C %s" % (rev, dest), shell=True,
                       cwd=R.REPO, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-300:])


def legacy_guard():
    """Network and out-of-sandbox access blocked; subprocess ALLOWED (legacy needs it)."""
    g = R.SITECUSTOMIZE
    cut = g.index("def _no_subprocess")
    return g[:cut]


def prepare(dest, rev):
    shutil.rmtree(dest, ignore_errors=True)
    os.makedirs(dest)
    bdir = os.path.join(dest, "bundle")
    shutil.copytree(BUNDLE, bdir)
    repo = os.path.join(dest, "repo")
    export_rev(rev, repo)
    space, ext = os.path.join(bdir, "space"), os.path.join(bdir, "external")
    for f in os.listdir(os.path.join(bdir, "repo")):
        if os.path.isfile(os.path.join(bdir, "repo", f)):
            shutil.copy(os.path.join(bdir, "repo", f), os.path.join(repo, f))
    shutil.rmtree(os.path.join(repo, "leg2_cache"), ignore_errors=True)
    shutil.copytree(os.path.join(bdir, "repo", "leg2_cache"), os.path.join(repo, "leg2_cache"))
    for f in os.listdir(os.path.join(bdir, "config")):
        shutil.copy(os.path.join(bdir, "config", f), os.path.join(repo, f))
    extdata = os.path.join(repo, "extdata")
    os.makedirs(extdata, exist_ok=True)
    for f in os.listdir(ext):
        shutil.copy(os.path.join(ext, f), os.path.join(extdata, f))
    changed = R.rewrite(repo, space, extdata)
    guard = os.path.join(dest, "guard")
    os.makedirs(guard)
    open(os.path.join(guard, "sitecustomize.py"), "w").write(legacy_guard())
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "TZ": "UTC", "LC_ALL": "C", "LANG": "C",
           "PYTHONHASHSEED": "0", "CASS_AS_OF": R.AS_OF, "CASS_SANDBOX": dest,
           "SOURCE_DATE_EPOCH": "1798761600", "HOME": dest,
           "PYTHONPATH": guard, "PYTHONDONTWRITEBYTECODE": "1"}
    return repo, env, changed


def run_legacy():
    repo, env, changed = prepare(SANDBOX, LEGACY_REVISION)
    sh = subprocess.run(["git", "show", "%s:sync_data.sh" % LEGACY_REVISION], cwd=R.REPO,
                        capture_output=True, text=True, check=True).stdout.splitlines()
    d01 = "\n".join(sh[11:624])          # body of `python3 - <<'PY'` (lines 12-624)
    d04 = "\n".join(sh[773:812])         # body of `python3 - <<'PY2'` (lines 774-812)
    steps = []

    def w(name, body):
        p = os.path.join(repo, "_legacy_%s.py" % name)
        open(p, "w").write(body)
        r = subprocess.run([sys.executable, p], cwd=repo, env=env, capture_output=True,
                           text=True, timeout=1800)
        steps.append({"step": name, "rc": r.returncode, "tail": (r.stdout or "")[-200:],
                      "stderr": (r.stderr or "")[-300:]})
        return r.returncode

    w("D-01", d01)
    w("D-04", d04)
    if os.path.exists(os.path.join(repo, "scrub_internal_keys.py")):
        r = subprocess.run([sys.executable, "scrub_internal_keys.py"], cwd=repo, env=env,
                           capture_output=True, text=True)
        steps.append({"step": "scrub_internal_keys.py", "rc": r.returncode,
                      "stderr": (r.stderr or "")[-200:]})
    gates = []
    r = subprocess.run([sys.executable, "reconcile_predictions.py", "--check"], cwd=repo,
                       env=env, capture_output=True, text=True)
    gates.append({"gate": "reconcile_predictions.py --check", "rc": r.returncode})
    vp = subprocess.run(["node", "verify_prod.js", "--mode=prepush", "--dir=" + repo,
                         "--auth-record=" + os.path.join(repo, "eligibility_authorization.json")],
                        cwd=repo, env=dict(env), capture_output=True, text=True, timeout=900)
    lines = (vp.stdout or "").splitlines()
    gates.append({"gate": "verify_prod.js --mode=prepush", "rc": vp.returncode,
                  "summary": next((l.strip() for l in reversed(lines) if l.strip().startswith("prepush:")), ""),
                  "fails": [l.strip() for l in lines if l.strip().startswith("[FAIL]")]})
    outs = {}
    for o in R.declared_outputs(repo):
        p = os.path.join(repo, o["path"])
        outs[o["path"]] = sha(open(p, "rb").read()) if os.path.isfile(p) else None
    return {"revision": LEGACY_REVISION, "sandbox": repo, "scripts_rewritten": len(changed),
            "steps": steps, "gates": gates, "outputs": outs}


def run_new():
    rec = R.run_once(BUNDLE, "/tmp/cass-2e-new-sandbox", PIN)
    return {"exit_code": rec["exit_code"],
            "outputs": {k: (v["sha256"] if v else None) for k, v in rec["outputs"].items()},
            "declared": rec["declared_outputs"],
            "gates": rec["gates"],
            "ownership_violations": rec.get("ownership_violations", []),
            "build_exit_code": rec.get("build_exit_code"),
            "outputs_digest": rec["outputs_digest"]}


legacy = run_legacy()
new = run_new()
rows = []
for o in new["declared"]:
    rel = o["path"]
    a, b = legacy["outputs"].get(rel), new["outputs"].get(rel)
    rows.append({"path": rel, "owner": o["owner"], "generated": o["generated"],
                 "legacy_sha256": a, "new_sha256": b,
                 "identical": a is not None and a == b})
out = {"bundle": BUNDLE, "pinned_bundle_digest": PIN, "as_of": R.AS_OF,
       "legacy_revision": LEGACY_REVISION, "new_revision": R.PINNED_REVISION,
       "legacy": legacy, "new": new, "equivalence": rows,
       "identical_count": sum(1 for r in rows if r["identical"]),
       "declared_count": len(rows),
       "differing": [r["path"] for r in rows if not r["identical"]],
       "legacy_gate": legacy["gates"][-1],
       "new_gate": new["gates"][-1] if new["gates"] else None}
out["exit_code"] = 0
json.dump(out, open(os.path.join(HERE, "legacy_equivalence.json"), "w"), indent=1, default=str)
print(json.dumps({"identical": out["identical_count"], "declared": out["declared_count"],
                  "differing": out["differing"],
                  "legacy_gate": out["legacy_gate"]["summary"], "new_gate": out["new_gate"]["summary"],
                  "legacy_fails": out["legacy_gate"]["fails"], "legacy_steps": legacy["steps"]},
                 indent=1)[:2500])
sys.exit(0)

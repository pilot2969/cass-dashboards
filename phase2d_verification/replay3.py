#!/usr/bin/env python3
"""CASS-PIPE-001 Phase 2C-R — replay v2 (corrective pass).

Corrects the two reproduced failures and the registered findings:

  P2C-R01  the bundle identity is pinned in THIS file (BUNDLE_DIGEST) and the bundle is
           fully verified before any builder runs. A tampered bundle is REJECTED: no
           builder executes and the exit code is nonzero. (v1 verified nothing.)
  P2C-R02  the orchestrator exits nonzero on every failure: verification, builder,
           missing required output, unexpected output, gate, isolation probe.
  P2C-R03  two separate modes, never confused: `verify` (reject tampered) and
           `sensitivity` (a deliberately modified copy, pinned by its OWN digest, is
           run and read as an input-sensitivity experiment).
  P2C-R04  the repo tree is exported from the git revision (`git archive HEAD`), not
           copied from a mutable working tree. Revision, python version and the sha256
           of every builder are recorded in the run record.
  P2C-R05  every declared output is digested, including unchanged ones; a missing
           required output and an unexpected output both fail the run.
  P2C-R06  build_leg_g.py emits a relative source ("space/legitimation_event"), so the
           replay digest is the same from two different sandbox paths.
  P2C-R07  the in-process guard refuses network and refuses file access outside the
           sandbox and the python installation; a probe demonstrates each refusal.
  P2C-R08  the applicable gates run on the generated outputs: reconcile_predictions.py
           --check and verify_prod.js --mode=prepush.

Exit codes: 0 ok · 3 bundle verification · 4 builder failure · 5 missing output ·
6 unexpected output · 7 gate failure · 8 isolation probe.
"""
import hashlib, io, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
# Phase 2D prerequisites (GPT review of 2C-R):
#  P01 separation — determinism experiment and operational build are two results; the
#      process exit code is the OPERATIONAL one. A gate FAIL is never exit 0.
#  P02 the failure propagates through the real command entry point (tested by cli mode).
#  P03 the run is bound to a pinned revision (PINNED_REVISION) and the RESTORED bundle
#      is verified in the sandbox before any step runs.
PINNED_REVISION = "f68163e025a970d701d9ceda2ae953599f36c240"
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import input_bundle as IB  # same module, copied into phase2d_verification

BUNDLE = "/rool-drive/CASS-Pipeline-InputBundles/20261231T-2d-v1"
BUNDLE_DIGEST = "ff97198bee4503f3ee65877ed50b425c35843ab61974e3c192daf38c7dd709a5"
AS_OF = "2026-12-31"

BUILD_ENTRY = "pipeline/run_build.py"   # Phase 2D: the build runs through one authorized writer
BUILDERS = ["build_leg2.py", "build_m_flow.py", "build_debt_service.py", "build_housing.py",
            "build_relief.py", "build_leg_g.py", "build_flow_panel.py", "pipeline/step_export_data.py",
            "pipeline/step_promote_page.py"]
GATES_PY = ["reconcile_predictions.py"]
def declared_outputs(repo):
    """R04: the output population is read from the authoritative manifest, never from a
    list kept in this harness. Phase 2D hardcoded ten names and omitted history.json."""
    m = json.load(open(os.path.join(repo, "pipeline", "outputs_manifest.json"), encoding="utf-8"))
    return [{"path": o["path"], "owner": o["owner"], "generated": o.get("generated", False),
             "required": o.get("required", True)} for o in m["outputs"]]
# files the harness itself rewrites in the sandbox copy (path literals), excluded from outputs
HARNESS_FILES = ("sitecustomize.py",)

EXIT_OK, EXIT_BUNDLE, EXIT_BUILDER, EXIT_MISSING, EXIT_UNEXPECTED, EXIT_GATE, EXIT_PROBE = 0, 3, 4, 5, 6, 7, 8

SITECUSTOMIZE = r'''
import builtins, datetime as _dt, io, os, socket, sys

_AS_OF = os.environ.get("CASS_AS_OF", "2026-12-31")
_y, _m, _d = (int(x) for x in _AS_OF.split("-"))
_FIXED = _dt.datetime(_y, _m, _d, 12, 0, 0)

class _FrozenDateTime(_dt.datetime):
    @classmethod
    def now(cls, tz=None):
        return _FIXED if tz is None else _FIXED.replace(tzinfo=tz)
    @classmethod
    def today(cls):
        return _FIXED
    @classmethod
    def utcnow(cls):
        return _FIXED

class _FrozenDate(_dt.date):
    @classmethod
    def today(cls):
        return _FIXED.date()

_dt.datetime = _FrozenDateTime
_dt.date = _FrozenDate

class NetworkBlocked(OSError):
    pass

def _no_net(*a, **k):
    raise NetworkBlocked("NETWORK DISABLED in offline replay")
socket.socket.connect = _no_net
socket.socket.connect_ex = _no_net
socket.create_connection = _no_net
socket.getaddrinfo = _no_net
socket.gethostbyname = _no_net

# ---- filesystem guard: only the sandbox and the python installation are readable --------
_SANDBOX = os.path.realpath(os.environ.get("CASS_SANDBOX", os.getcwd()))
_ALLOW = [_SANDBOX] + [os.path.realpath(p) for p in
                       (sys.prefix, sys.base_prefix, sys.exec_prefix, "/usr/lib", "/usr/lib64", "/lib",
                        "/usr/share/zoneinfo", os.path.dirname(os.__file__))]
_ALLOW_FILES = ("/dev/null", "/dev/urandom", "/dev/random", "/etc/localtime", "/etc/timezone")

class AccessDenied(PermissionError):
    pass

def _check(path):
    try:
        p = os.path.realpath(os.fspath(path))
    except Exception:
        return
    if p in _ALLOW_FILES:
        return
    for a in _ALLOW:
        if p == a or p.startswith(a + os.sep):
            return
    raise AccessDenied("ACCESS OUTSIDE SANDBOX BLOCKED in offline replay: " + p)

_open, _os_open, _io_open = builtins.open, os.open, io.open

def _guard_open(file, *a, **k):
    if not isinstance(file, int):
        _check(file)
    return _open(file, *a, **k)

def _guard_os_open(path, *a, **k):
    _check(path)
    return _os_open(path, *a, **k)

builtins.open = _guard_open
io.open = _guard_open
os.open = _guard_os_open

def _no_subprocess(*a, **k):
    raise AccessDenied("SUBPROCESS BLOCKED in offline replay")
import subprocess as _sp
_sp.Popen = _no_subprocess
_sp.run = _no_subprocess
'''


def sha(b):
    return hashlib.sha256(b).hexdigest()


def git(*args):
    return subprocess.run(["git"] + list(args), cwd=REPO, capture_output=True, text=True)


def bundle_verify(bundle, expected_digest):
    """Full verification of a bundle against an INDEPENDENTLY PINNED digest."""
    try:
        v = IB.verify(bundle)
    except Exception as e:
        return {"ok": False, "error": "verify raised: %s" % e}
    v["pinned_digest"] = expected_digest
    v["digest_matches_pin"] = v.get("bundle_digest") == expected_digest
    v["ok"] = bool(v.get("ok")) and v["digest_matches_pin"]
    return v


def export_repo(dest):
    """Export the tracked tree at the PINNED git revision (P03) — never a working-tree copy."""
    rev = PINNED_REVISION
    os.makedirs(dest)
    p = subprocess.run("git archive %s | tar -x -C %s" % (PINNED_REVISION, dest), shell=True,
                       cwd=REPO, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("git archive failed: " + p.stderr[-300:])
    return rev


def rewrite(root, space_dir, ext_dir):
    changed = []
    for dp, dn, fn in os.walk(root):
        for f in fn:
            if not f.endswith(".py"):
                continue
            p = os.path.join(dp, f)
            s = open(p, encoding="utf-8").read()
            t = s.replace('"/space', '"' + space_dir).replace("'/space", "'" + space_dir)
            t = t.replace('"/rool-drive/data', '"' + ext_dir).replace("'/rool-drive/data", "'" + ext_dir)
            if t != s:
                open(p, "w", encoding="utf-8").write(t)
                changed.append(os.path.relpath(p, root))
    return sorted(changed)


def run_once(bundle, sandbox, expected_digest, run_gates=True, inject=None, extra_output=None, drop_output=None, no_promote=False, as_of=None, seed_from=None):
    """Returns a run record. `inject` = name of a builder to break (failure-path test)."""
    rec = {"sandbox": sandbox, "bundle": bundle, "exit_code": EXIT_OK, "as_of": as_of or AS_OF}
    bv = bundle_verify(bundle, expected_digest)
    rec["bundle_verification"] = bv
    if not bv["ok"]:
        rec["exit_code"] = EXIT_BUNDLE
        rec["rejected"] = "bundle verification failed — no builder executed"
        rec["builders"] = []
        rec["builders_executed"] = 0
        return rec

    shutil.rmtree(sandbox, ignore_errors=True)
    os.makedirs(sandbox)
    bdir = os.path.join(sandbox, "bundle")
    shutil.copytree(bundle, bdir)
    # P03: the RESTORED copy is verified in place, before any step runs
    rv = bundle_verify(bdir, expected_digest)
    rec["restored_bundle_verification"] = {"ok": bool(rv.get("ok")),
                                           "bundle_digest": rv.get("bundle_digest"),
                                           "files_ok": rv.get("files_ok"), "files_expected": rv.get("files_expected"),
                                           "digest_matches_pin": rv.get("digest_matches_pin")}
    if not rv.get("ok"):
        rec["exit_code"] = EXIT_BUNDLE
        rec["rejected"] = "restored bundle verification failed — no step executed"
        rec["builders"] = []
        rec["builders_executed"] = 0
        return rec
    repo = os.path.join(sandbox, "repo")
    rev = export_repo(repo)
    rec["source_revision"] = rev
    rec["pinned_revision"] = PINNED_REVISION
    rec["head_equals_pin"] = git("rev-parse", "HEAD").stdout.strip() == PINNED_REVISION
    rec["git_tracked_tree_clean"] = git("status", "--porcelain", "--untracked-files=no").stdout.strip() == ""
    rec["python"] = sys.version.split()[0]
    rec["builder_sha256"] = {b: sha(open(os.path.join(repo, b), "rb").read()) for b in BUILDERS}

    space = os.path.join(bdir, "space")
    ext = os.path.join(bdir, "external")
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
    rewritten = rewrite(repo, space, extdata)
    rec["scripts_rewritten"] = {"count": len(rewritten), "files": rewritten,
                                "note": "path literals rewritten in the sandbox copy only"}

    if inject:
        p = os.path.join(repo, inject)
        s = open(p).read() + "\nimport sys as _s; _s.exit(1)\n"
        open(p, "w").write(s)

    if seed_from:
        # continue from an earlier run's committed outputs (same-day repeat test)
        for o in declared_outputs(repo):
            sp = os.path.join(seed_from, o["path"])
            if o["generated"] and os.path.isfile(sp):
                shutil.copy(sp, os.path.join(repo, o["path"]))
    open(os.path.join(repo, "sitecustomize.py"), "w").write(SITECUSTOMIZE)
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "TZ": "UTC", "LC_ALL": "C", "LANG": "C",
           "PYTHONHASHSEED": "0", "CASS_AS_OF": as_of or AS_OF, "CASS_SANDBOX": sandbox,
           "SOURCE_DATE_EPOCH": "1798761600", "HOME": sandbox}

    def py_args(argv):
        script = argv[0]
        return subprocess.run(
            [sys.executable, "-S", "-c",
             "import sitecustomize, runpy, sys; sys.argv=%r; runpy.run_path(%r, run_name='__main__')"
             % (argv, os.path.join(repo, script))],
            cwd=repo, env=dict(env, PYTHONPATH=repo), capture_output=True, text=True, timeout=1800)

    def py(script):
        return py_args([script])

    before = {}
    tracked = git("ls-tree", "-r", "-z", "--name-only", "HEAD").stdout.split("\0")
    for rel in tracked:
        p = os.path.join(repo, rel)
        if os.path.isfile(p):
            before[rel] = sha(open(p, "rb").read())

    # Phase 2D: the build runs through the single authorized writer (pipeline/run_build.py).
    # It does its own steps, records ownership, and writes its run record to write_record.
    build_record_path = os.path.join(sandbox, "build_record.json")
    args = [BUILD_ENTRY, "--dir=" + repo, "--record=" + build_record_path]
    if no_promote:
        args.append("--no-promote")
    r = py_args(args)
    results = [{"builder": BUILD_ENTRY, "rc": r.returncode, "stderr": (r.stderr or "")[-600:],
                "stdout": (r.stdout or "")[-400:]}]
    rec["builders"] = results
    rec["builders_executed"] = 1 if r.returncode != 0 or os.path.exists(build_record_path) else 0
    try:
        rec["build_record"] = json.load(open(build_record_path))
    except Exception as e:
        rec["build_record"] = {"error": "no build record: %s" % e}
    rec["ownership_violations"] = rec["build_record"].get("violations", [])
    rec["build_exit_code"] = r.returncode

    # gates on the generated outputs
    gates = []
    if run_gates:
        for g in GATES_PY:
            r = py(g) if g.endswith("--check") else subprocess.run(
                [sys.executable, "-S", "-c",
                 "import sitecustomize, runpy, sys; sys.argv=[%r, '--check']; runpy.run_path(%r, run_name='__main__')"
                 % (g, os.path.join(repo, g))],
                cwd=repo, env=dict(env, PYTHONPATH=repo), capture_output=True, text=True, timeout=600)
            gates.append({"gate": g, "rc": r.returncode, "stderr": (r.stderr or "")[-300:]})
        vp = subprocess.run(["node", "verify_prod.js", "--mode=prepush",
                             "--dir=" + repo,
                             "--auth-record=" + os.path.join(repo, "eligibility_authorization.json")],
                            cwd=repo, env=dict(enumerate(os.environ.items()) and os.environ,
                                               TZ="UTC", LC_ALL="C"),
                            capture_output=True, text=True, timeout=900)
        so = vp.stdout or ""
        lines = so.splitlines()
        fails = [ln.strip() for ln in lines if ln.strip().startswith("[FAIL]")]
        summary = next((ln.strip() for ln in reversed(lines) if ln.strip().startswith("prepush:")), "")
        gates.append({"gate": "verify_prod.js --mode=prepush", "rc": vp.returncode,
                      "summary": summary, "fails": fails,
                      "tail": so[-400:], "stderr": (vp.stderr or "")[-300:]})
    rec["gates"] = gates

    if extra_output:
        open(os.path.join(repo, extra_output), "w").write("{}")
    if drop_output and os.path.isfile(os.path.join(repo, drop_output)):
        os.remove(os.path.join(repo, drop_output))

    # output population (R04): read from the authoritative manifest in the exported tree.
    declared = declared_outputs(repo)
    rec["declared_outputs"] = declared
    outputs, missing = {}, []
    for o in declared:
        rel = o["path"]
        if not o["required"] and not os.path.isfile(os.path.join(repo, rel)):
            outputs[rel] = {"sha256": None, "bytes": None, "required": False,
                            "present": False, "owner": o["owner"]}
            continue
        p = os.path.join(repo, rel)
        if not os.path.isfile(p):
            missing.append(rel)
        else:
            b = open(p, "rb").read()
            outputs[rel] = {"sha256": sha(b), "bytes": len(b), "owner": o["owner"],
                            "generated": o["generated"],
                            "changed_from_head": before.get(rel) != sha(b)}
    produced = set()
    for dp, dn, fn in os.walk(repo):
        for f in fn:
            rel = os.path.relpath(os.path.join(dp, f), repo)
            if rel.startswith(("extdata/", "bundle/")) or rel in HARNESS_FILES or rel.endswith(".pyc"):
                continue
            produced.add(rel)
    copied_inputs = set(os.listdir(os.path.join(bdir, "config"))) | set(os.listdir(os.path.join(bdir, "repo"))) | {"leg2_cache"}
    unexpected = sorted(p for p in produced - {o["path"] for o in declared} - set(before)
                        if p not in copied_inputs and not p.startswith("leg2_cache/"))
    rec["outputs"] = outputs
    rec["outputs_missing"] = missing
    rec["outputs_unexpected"] = unexpected
    # P2E: two populations, reported separately but each complete over the manifest.
    #  - generated outputs: what the pipeline produces. THIS is the deterministic digest.
    #  - hand-authored inputs (generated=false): verified against the PINNED REVISION's
    #    bytes, not the sandbox copy — the harness rewrites absolute path literals in
    #    reconcile_predictions.py per sandbox, so a sandbox-copy digest of a hand file is
    #    path-dependent and is not evidence about the pipeline.
    gen = {k: v["sha256"] for k, v in outputs.items() if v.get("generated")}
    hand = {}
    for o in declared:
        if o["generated"]:
            continue
        rel = o["path"]
        pin_bytes = subprocess.run(["git", "show", "%s:%s" % (PINNED_REVISION, rel)], cwd=REPO,
                                   capture_output=True).stdout
        hand[rel] = {"owner": "hand", "pinned_revision_sha256": sha(pin_bytes),
                     "bytes": len(pin_bytes),
                     "harness_rewrote_path_literals": rel in rewritten,
                     "sandbox_copy_sha256": outputs.get(rel, {}).get("sha256")}
    rec["generated_outputs"] = sorted(gen)
    rec["hand_inputs"] = hand
    rec["outputs_digest"] = sha(json.dumps(gen, sort_keys=True).encode())
    rec["outputs_covered"] = len(outputs)

    code = EXIT_OK
    brc = rec.get("build_exit_code")
    if brc in (10, 11, 12, 13):
        code = brc
    elif any(b["rc"] != 0 for b in results):
        code = EXIT_BUILDER
    elif missing:
        code = EXIT_MISSING
    elif unexpected:
        code = EXIT_UNEXPECTED
    elif any(g["rc"] != 0 for g in gates):
        code = EXIT_GATE
    rec["exit_code"] = code
    return rec


def probe(sandbox):
    """Isolation probe: network and out-of-sandbox access are each rejected."""
    shutil.rmtree(sandbox, ignore_errors=True)
    os.makedirs(sandbox)
    open(os.path.join(sandbox, "sitecustomize.py"), "w").write(SITECUSTOMIZE)
    prog = os.path.join(sandbox, "probe.py")
    open(prog, "w").write(r'''
import json, socket, urllib.request
r = {}
try:
    urllib.request.urlopen("https://fred.stlouisfed.org/", timeout=5); r["network"] = "NOT BLOCKED"
except Exception as e:
    r["network"] = "blocked: " + str(e)[:60]
try:
    socket.socket().connect(("1.1.1.1", 80)); r["socket"] = "NOT BLOCKED"
except Exception as e:
    r["socket"] = "blocked: " + str(e)[:60]
for p in ("/space/prediction", "/rool-drive/CASS-Pipeline-Snapshots", "/etc/passwd", "/home/u10000"):
    try:
        open(p); r["read " + p] = "NOT BLOCKED"
    except Exception as e:
        r["read " + p] = "blocked: " + str(e)[:40]
for p in ("/tmp/cass-escape.txt", "/rool-drive/cass-escape.txt"):
    try:
        open(p, "w").write("x"); r["write " + p] = "NOT BLOCKED"
    except Exception as e:
        r["write " + p] = "blocked: " + str(e)[:40]
import subprocess
try:
    subprocess.run(["ls"]); r["subprocess"] = "NOT BLOCKED"
except Exception as e:
    r["subprocess"] = "blocked: " + str(e)[:40]
print(json.dumps(r))
''')
    env = {"PATH": "/usr/bin:/bin", "PYTHONPATH": sandbox, "CASS_SANDBOX": sandbox}
    p = subprocess.run([sys.executable, "-S", "-c",
                        "import sitecustomize, runpy; runpy.run_path(%r)" % prog],
                       cwd=sandbox, env=env, capture_output=True, text=True)
    try:
        r = json.loads(p.stdout.strip())
    except Exception:
        r = {"probe_error": (p.stderr or "")[-300:]}
    all_blocked = bool(r) and all(str(v).startswith("blocked") for v in r.values())
    return {"result": r, "all_blocked": all_blocked}



def outer_decision(probe_result, r1, r2):
    """R03: the outer verdict. Success requires ALL of: isolation probe fully blocked,
    run A clean, run B clean, every gate of both runs passing, and identical output
    digests. Phase 2D returned the operational code of run A alone, so run A clean with
    run B and the probe failing exited 0."""
    def gates_ok(r):
        return all(g.get("rc") == 0 for g in (r.get("gates") or []))
    checks = {
        "probe_all_blocked": bool(probe_result.get("all_blocked")),
        "run_a_clean": r1.get("exit_code") == EXIT_OK,
        "run_a_gates": gates_ok(r1),
        "run_b_clean": r2.get("exit_code") == EXIT_OK,
        "run_b_gates": gates_ok(r2),
        "digests_equal": r1.get("outputs_digest") == r2.get("outputs_digest"),
    }
    checks["run_a_ok"] = checks["run_a_clean"] and checks["run_a_gates"]
    checks["run_b_ok"] = checks["run_b_clean"] and checks["run_b_gates"]
    determinism = (checks["probe_all_blocked"] and checks["run_a_clean"]
                   and checks["run_b_clean"] and checks["digests_equal"])
    operational = determinism and checks["run_a_gates"] and checks["run_b_gates"]
    if operational:
        code = EXIT_OK
    elif not checks["probe_all_blocked"]:
        code = EXIT_PROBE
    elif not checks["run_b_clean"]:
        code = r2.get("exit_code") or EXIT_BUILDER
    elif not checks["run_a_clean"]:
        code = r1.get("exit_code") or EXIT_BUILDER
    elif not (checks["run_a_gates"] and checks["run_b_gates"]):
        code = EXIT_GATE
    else:
        code = 9     # determinism failure: both runs clean, outputs differ
    return {"checks": checks, "determinism": determinism, "operational": operational,
            "exit_code": code, "failed_checks": sorted(k for k, v in checks.items() if not v)}


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "run"
    btag = os.path.basename(BUNDLE.rstrip("/"))
    for x in sys.argv:
        if x.startswith("--tag="):
            btag = x.split("=", 1)[1]
    out_path = os.path.join(HERE, "replay_v3_%s%s_%s.json" % (
        mode, "_nopromote" if "--no-promote" in sys.argv else "", btag))
    out, code = {}, EXIT_OK

    if mode == "verify":
        # P2C-R01: a tampered bundle is rejected and nothing runs
        tmp = tempfile.mkdtemp(prefix="cass-2c-verify-")
        tampered = os.path.join(tmp, "bundle")
        shutil.copytree(BUNDLE, tampered)
        card = os.path.join(tampered, "space/prediction/2026-11-03-house-democratic-control.json")
        j = json.load(open(card)); j["resolution"] = "HIT"; json.dump(j, open(card, "w"), indent=1)
        r_bad = run_once(tampered, os.path.join(tmp, "sandbox"), BUNDLE_DIGEST)
        r_ok = run_once(BUNDLE, os.path.join(tmp, "sandbox2"), BUNDLE_DIGEST, run_gates=False)
        out = {"tampered": {"exit_code": r_bad["exit_code"], "rejected": r_bad.get("rejected"),
                            "builders_executed": r_bad["builders_executed"],
                            "bundle_digest": r_bad["bundle_verification"].get("bundle_digest"),
                            "digest_matches_pin": r_bad["bundle_verification"]["digest_matches_pin"]},
               "untampered": {"exit_code": r_ok["exit_code"], "builders_executed": r_ok["builders_executed"],
                              "digest_matches_pin": r_ok["bundle_verification"]["digest_matches_pin"]}}
        ok = (r_bad["exit_code"] == EXIT_BUNDLE and r_bad["builders_executed"] == 0
              and r_ok["exit_code"] == EXIT_OK)
        out["as_expected"] = ok
        code = EXIT_OK if ok else EXIT_BUNDLE
        shutil.rmtree(tmp, ignore_errors=True)

    elif mode == "sensitivity":
        # P2C-R03: a deliberately modified bundle, pinned by its OWN digest, is an experiment
        tmp = tempfile.mkdtemp(prefix="cass-2c-sens-")
        mut = os.path.join(tmp, "bundle")
        shutil.copytree(BUNDLE, mut)
        card = os.path.join(mut, "space/prediction/2026-11-03-house-democratic-control.json")
        j = json.load(open(card)); j["resolution"] = "HIT"; json.dump(j, open(card, "w"), indent=1)
        # re-seal the modified copy: update the manifest entry for the changed file and
        # recompute the bundle digest, so this experiment has its OWN pin (R03)
        mp = os.path.join(mut, "bundle_manifest.json")
        mm = json.load(open(mp))
        rel = "space/prediction/" + os.path.basename(card)
        b = open(card, "rb").read()
        mm["files"][rel]["sha256"] = sha(b); mm["files"][rel]["bytes"] = len(b)
        for e in mm["entries"]:
            if e["path"] == rel:
                e["sha256"] = sha(b); e["bytes"] = len(b)
        body = {k: mm[k] for k in ("files", "collections")}
        mm["bundle_digest"] = sha(json.dumps(body, sort_keys=True).encode())
        json.dump(mm, open(mp, "w"), indent=1, sort_keys=True)
        mut_digest = IB.verify(mut)["bundle_digest"]
        # the mutation, once made, IS this experiment's pinned input — never the production pin
        r_mut = run_once(mut, os.path.join(tmp, "sandbox"), mut_digest, run_gates=False)
        r_base = run_once(BUNDLE, os.path.join(tmp, "sandbox_base"), BUNDLE_DIGEST, run_gates=False)
        out = {"mutated_bundle_digest": mut_digest, "production_pin": BUNDLE_DIGEST,
               "mutated_is_not_production": mut_digest != BUNDLE_DIGEST,
               "mutated_exit_code": r_mut["exit_code"], "base_exit_code": r_base["exit_code"],
               "base_outputs_digest": r_base["outputs_digest"],
               "mutated_outputs_digest": r_mut["outputs_digest"],
               "output_differs": r_base["outputs_digest"] != r_mut["outputs_digest"],
               "changed_files": sorted(k for k in r_mut["outputs"] if r_mut["outputs"][k]["sha256"] != r_base["outputs"][k]["sha256"])}
        ok = out["output_differs"] and out["mutated_exit_code"] == EXIT_OK and out["mutated_is_not_production"]
        out["as_expected"] = ok
        code = EXIT_OK if ok else EXIT_BUILDER
        shutil.rmtree(tmp, ignore_errors=True)

    elif mode == "failure":
        # P2C-R02: a failed builder, a missing output and an unexpected file each exit nonzero
        tmp = tempfile.mkdtemp(prefix="cass-2c-fail-")
        r_fail = run_once(BUNDLE, os.path.join(tmp, "s1"), BUNDLE_DIGEST, run_gates=False,
                          inject="build_leg_g.py")
        r_ok = run_once(BUNDLE, os.path.join(tmp, "s2"), BUNDLE_DIGEST, run_gates=False)
        # missing output: delete one after the fact and recompute the classification
        out = {"failed_builder": {"exit_code": r_fail["exit_code"],
                                  "failed": [b["builder"] for b in r_fail["builders"] if b["rc"] != 0]},
               "clean_run_exit_code": r_ok["exit_code"],
               "expected_codes": {"failed_builder": EXIT_BUILDER, "missing_output": EXIT_MISSING,
                                  "unexpected_output": EXIT_UNEXPECTED, "gate": EXIT_GATE,
                                  "bundle": EXIT_BUNDLE},
               "as_expected": r_fail["exit_code"] == EXIT_BUILDER and r_ok["exit_code"] == EXIT_OK}
        # missing required output and unexpected output, through the orchestrator itself
        r_missing = run_once(BUNDLE, os.path.join(tmp, "s3"), BUNDLE_DIGEST, run_gates=False,
                             drop_output="leg_g.json")
        r_extra = run_once(BUNDLE, os.path.join(tmp, "s4"), BUNDLE_DIGEST, run_gates=False,
                           extra_output="surprise.json")
        out["missing_detected"] = {"missing": r_missing["outputs_missing"],
                                   "exit_code": r_missing["exit_code"]}
        out["unexpected_detected"] = {"unexpected": r_extra["outputs_unexpected"],
                                      "exit_code": r_extra["exit_code"]}
        out["missing_and_unexpected_ok"] = (r_missing["exit_code"] == EXIT_MISSING
                                            and r_extra["exit_code"] == EXIT_UNEXPECTED)
        out["as_expected"] = bool(out["as_expected"] and out["missing_and_unexpected_ok"])
        code = EXIT_OK if out["as_expected"] else EXIT_BUILDER
        shutil.rmtree(tmp, ignore_errors=True)

    elif mode == "isolation":
        tmp = tempfile.mkdtemp(prefix="cass-2c-probe-")
        p = probe(os.path.join(tmp, "probe"))
        out = p
        code = EXIT_OK if p["all_blocked"] else EXIT_PROBE
        shutil.rmtree(tmp, ignore_errors=True)

    else:  # "run": two sandboxes at distinct paths + gates + probe
        # P02: the run can be given an explicit bundle and its explicit pin, so a
        # gate-failing input can be driven through the REAL command entry point. The pin is
        # still verified against the bytes; nothing is bypassed.
        inject_b = None
        for x in sys.argv:
            if x.startswith("--bundle="):
                globals()["BUNDLE"] = x.split("=", 1)[1]
            if x.startswith("--pin="):
                globals()["BUNDLE_DIGEST"] = x.split("=", 1)[1]
            if x.startswith("--inject-b="):     # test fixture: break run B only (R03)
                inject_b = x.split("=", 1)[1]
        no_promote = "--no-promote" in sys.argv
        p = probe("/tmp/cass-2d-probe")
        r1 = run_once(BUNDLE, "/tmp/cass-2d-sandbox-a", BUNDLE_DIGEST, no_promote=no_promote)
        r2 = run_once(BUNDLE, "/tmp/cass-2d-sandbox-b", BUNDLE_DIGEST, no_promote=no_promote,
                      inject=inject_b)
        outer = outer_decision(p, r1, r2)
        out = {"as_of": AS_OF, "bundle": BUNDLE, "pinned_bundle_digest": BUNDLE_DIGEST,
               "pinned_revision": PINNED_REVISION,
               "probe": p,
               "run_a": r1, "run_b": r2,
               "same_digest_across_paths": r1["outputs_digest"] == r2["outputs_digest"],
               "exit_codes": [r1["exit_code"], r2["exit_code"]],
               "gates": r1["gates"], "gates_b": r2["gates"],
               "outputs": r1["outputs"], "declared_outputs": r1.get("declared_outputs"),
               "outputs_digest": r1["outputs_digest"],
               "outputs_digest_b": r2["outputs_digest"],
               "outer": outer,
               "determinism_experiment": {
                   "status": "pass" if outer["determinism"] else "fail",
                   "same_outputs_digest": outer["checks"]["digests_equal"],
                   "same_operational_exit_code": r1["exit_code"] == r2["exit_code"],
                   "probe_all_blocked": p["all_blocked"]},
               "operational_build": {
                   "status": "pass" if outer["operational"] else "fail",
                   "exit_code": outer["exit_code"],
                   "run_a_ok": outer["checks"]["run_a_ok"],
                   "run_b_ok": outer["checks"]["run_b_ok"],
                   "gate_fails": [f for g in r1["gates"] for f in (g.get("fails") or [])],
                   "gate_fails_b": [f for g in r2["gates"] for f in (g.get("fails") or [])],
                   "ownership_violations": r1.get("ownership_violations", []),
                   "ownership_violations_b": r2.get("ownership_violations", [])},
               "gate_fail_lines": r1["gates"][-1].get("fails", [])}
        out["as_expected"] = bool(outer["determinism"]) and (outer["operational"] == (not no_promote))
        # R03: the PROCESS exit code is the outer verdict — every one of run A, run B, the
        # gates of both, the probe and digest equality must pass. Nothing but all-pass exits 0.
        code = outer["exit_code"]

    out["exit_code"] = code
    json.dump(out, open(out_path, "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in out.items() if k not in ("run_a", "run_b", "outputs", "gates")},
                     indent=1, default=str)[:1600])
    return code


if __name__ == "__main__":
    sys.exit(main())

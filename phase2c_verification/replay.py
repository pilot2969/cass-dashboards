#!/usr/bin/env python3
"""CASS-PIPE-001 Phase 2C — deterministic, cache-fed, offline replay from a pinned bundle.

Every run:
  - restores the input bundle to a fresh sandbox (never reads /space or /rool-drive)
  - copies the repo tree at the branch head, rewrites the hard-coded /space and
    /rool-drive/data path literals in the copies to the sandbox
  - pins the environment: TZ=UTC, LC_ALL=C, PYTHONHASHSEED=0, CASS_AS_OF (logical as-of date)
  - injects a sitecustomize that (a) freezes the clock at the as-of date, (b) refuses any
    socket connection, (c) refuses any read of a path under the live /space or /rool-drive
  - runs the cache-fed offline builders in order
  - records the sha256 of every file the build produced or changed

Two runs from the same bundle must give identical output digests. A run from a bundle with
one input mutated must give a different digest (proves the output is derived from the input).
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
BUNDLE = "/rool-drive/CASS-Pipeline-InputBundles/20261231T-2c-v1"
AS_OF = "2026-12-31"

BUILDERS = ["build_leg2.py", "build_m_flow.py", "build_debt_service.py", "build_housing.py",
            "build_relief.py", "build_leg_g.py", "build_flow_panel.py", "build_register.py"]
INPUT_FILES = ("data.json", "leg2_panel.json", "leg2_law_series.json", "m_flow.json",
               "debt_service.json", "housing.json", "relief.json", "leg_g.json",
               "flow_panel.json", "Internal Telemetry.html", "_head.html", "_tail.html")

SITECUSTOMIZE = r'''
import builtins, datetime as _dt, socket, sys, os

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

def _blocked_connect(self, address, *a, **k):
    raise OSError("NETWORK DISABLED in offline replay: %r" % (address,))
socket.socket.connect = _blocked_connect
socket.create_connection = lambda *a, **k: (_ for _ in ()).throw(OSError("NETWORK DISABLED in offline replay"))

_open = builtins.open
_DENY = ("/space/", "/rool-drive/")
def _guard_open(file, *a, **k):
    try:
        p = os.path.abspath(str(file))
    except Exception:
        return _open(file, *a, **k)
    if p.startswith(_DENY):
        raise PermissionError("LIVE SOURCE ACCESS BLOCKED in offline replay: " + p)
    return _open(file, *a, **k)
builtins.open = _guard_open
'''


def sha(b):
    return hashlib.sha256(b).hexdigest()


def restore_bundle(bundle, dest):
    shutil.rmtree(dest, ignore_errors=True)
    shutil.copytree(bundle, dest)


def rewrite(root, space_dir, ext_dir):
    n = 0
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
                n += 1
    return n


def run_once(bundle, sandbox="/tmp/cass-2c-sandbox"):
    tmp = sandbox
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    bdir = os.path.join(tmp, "bundle")
    restore_bundle(bundle, bdir)
    repo = os.path.join(tmp, "repo")
    shutil.copytree(REPO, repo, ignore=shutil.ignore_patterns(".git", "__pycache__", "phase2c_verification"))
    repo = os.path.join(tmp, "repo")
    space = os.path.join(bdir, "space")
    ext = os.path.join(bdir, "external")
    # caches and config land in the repo copy at their repo-relative names
    for f in os.listdir(os.path.join(bdir, "repo")):
        if os.path.isfile(os.path.join(bdir, "repo", f)):
            shutil.copy(os.path.join(bdir, "repo", f), os.path.join(repo, f))
    if os.path.isdir(os.path.join(bdir, "repo", "leg2_cache")):
        shutil.rmtree(os.path.join(repo, "leg2_cache"), ignore_errors=True)
        shutil.copytree(os.path.join(bdir, "repo", "leg2_cache"), os.path.join(repo, "leg2_cache"))
    for f in os.listdir(os.path.join(bdir, "config")):
        shutil.copy(os.path.join(bdir, "config", f), os.path.join(repo, f))
    os.makedirs(os.path.join(repo, "extdata"), exist_ok=True)
    for f in os.listdir(ext):
        shutil.copy(os.path.join(ext, f), os.path.join(repo, "extdata", f))
    rewritten = rewrite(repo, space, os.path.join(repo, "extdata"))
    open(os.path.join(repo, "sitecustomize.py"), "w").write(SITECUSTOMIZE)

    env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "TZ": "UTC", "LC_ALL": "C", "LANG": "C",
           "PYTHONHASHSEED": "0", "CASS_AS_OF": AS_OF, "SOURCE_DATE_EPOCH": "1798761600",
           "HOME": tmp, "PYTHONPATH": repo}

    before = {}
    for dp, dn, fn in os.walk(repo):
        for f in fn:
            p = os.path.join(dp, f)
            before[os.path.relpath(p, repo)] = sha(open(p, "rb").read())

    results, outputs = [], {}
    for b in BUILDERS:
        r = subprocess.run([sys.executable, "-S", "-c",
                            "import sitecustomize, runpy, sys; sys.argv=[%r]; runpy.run_path(%r, run_name='__main__')"
                            % (b, os.path.join(repo, b))],
                           cwd=repo, env=env, capture_output=True, text=True, timeout=600)
        results.append({"builder": b, "rc": r.returncode,
                        "stderr": (r.stderr or "")[-300:], "stdout": (r.stdout or "")[-150:]})
    for dp, dn, fn in os.walk(repo):
        for f in fn:
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, repo)
            if rel.startswith(("extdata/", "sitecustomize.py")) or rel.endswith(".pyc"):
                continue
            d = sha(open(p, "rb").read())
            if before.get(rel) != d:
                outputs[rel] = d
    return {"sandbox": tmp, "builders": results, "rewritten_scripts": rewritten,
            "outputs_changed": dict(sorted(outputs.items())),
            "outputs_digest": sha(json.dumps(dict(sorted(outputs.items())), sort_keys=True).encode())}


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "determinism"
    out = {}
    if mode == "determinism":
        r1 = run_once(BUNDLE)
        r2 = run_once(BUNDLE)
        r3 = run_once(BUNDLE, sandbox="/tmp/cass-2c-sandbox-alt")
        out = {"as_of": AS_OF, "bundle": BUNDLE,
               "sandbox": "/tmp/cass-2c-sandbox",
               "alternate_sandbox_digest": r3["outputs_digest"],
               "path_dependent": r3["outputs_digest"] != r1["outputs_digest"],
               "path_dependent_files": sorted(k for k in set(r3["outputs_changed"]) | set(r1["outputs_changed"])
                                              if r3["outputs_changed"].get(k) != r1["outputs_changed"].get(k)),
               "run1": r1, "run2": r2,
               "identical": r1["outputs_digest"] == r2["outputs_digest"],
               "outputs_changed": r1["outputs_changed"],
               "all_builders_rc0": all(b["rc"] == 0 for b in r1["builders"]) and all(b["rc"] == 0 for b in r2["builders"])}
    elif mode == "negative":
        tmp = tempfile.mkdtemp(prefix="cass-2c-neg-")
        mut = os.path.join(tmp, "bundle")
        shutil.copytree(BUNDLE, mut)
        # mutate one prediction card: a resolution field, self-consistent with nothing else
        card = os.path.join(mut, "space/prediction/2026-11-03-house-democratic-control.json")
        if not os.path.isfile(card):
            card = sorted(os.path.join(mut, "space/prediction", f) for f in os.listdir(os.path.join(mut, "space/prediction")))[0]
        j = json.load(open(card)); j["resolution"] = "HIT"; json.dump(j, open(card, "w"), indent=1)
        r = run_once(mut)
        base = run_once(BUNDLE)
        out = {"mutated_input": os.path.relpath(card, mut), "rc0": all(b["rc"] == 0 for b in r["builders"]),
               "base_digest": base["outputs_digest"], "mutated_digest": r["outputs_digest"],
               "output_differs": base["outputs_digest"] != r["outputs_digest"],
               "changed_files": sorted(set(r["outputs_changed"]) ^ set(base["outputs_changed"]))[:10]}
        shutil.rmtree(tmp, ignore_errors=True)
    json.dump(out, open(os.path.join(HERE, "replay_%s.json" % mode), "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k not in ("run1", "run2", "outputs_changed")}, indent=1)[:1500])
    if "run1" in out:
        print([ (b["builder"], b["rc"]) for b in out["run1"]["builders"]])
        for b in out["run1"]["builders"]:
            if b["rc"]: print(b["builder"], b["stderr"][-300:])
    return 0


if __name__ == "__main__":
    sys.exit(main())

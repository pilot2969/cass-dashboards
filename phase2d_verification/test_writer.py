#!/usr/bin/env python3
"""Phase 2D — the authorized writer: fence, ownership, undeclared change, deletion.

Six cases on an isolated fixture repo (never the board):
  1 clean           — each step writes its own declared output           -> 0, no violations
  2 competing writer— a live fence is held by another run               -> 10 (FenceHeld)
  3 stale token     — the fence is stale (dead pid / expired)           -> takeover recorded, 0
  4 unauthorized    — a step writes an output owned by another step     -> 11
  5 undeclared      — a step creates a file the manifest does not know  -> 12
  6 deletion        — a declared required output is removed             -> 13
"""
import json, os, shutil, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "pipeline"))
import authorized_writer as AW

ROOT = "/tmp/cass-2d-writer-fixture"


def make(manifest, files=("a.json", "b.json")):
    shutil.rmtree(ROOT, ignore_errors=True)
    shutil.rmtree(ROOT + "-fence", ignore_errors=True)
    os.makedirs(ROOT)
    for f in files:
        open(os.path.join(ROOT, f), "w").write('{"v":0}')
    json.dump(manifest, open(os.path.join(ROOT, "manifest.json"), "w"))
    return ROOT


MAN = {"outputs": [
    {"path": "a.json", "owner": "step_a", "generated": True, "required": True},
    {"path": "b.json", "owner": "step_b", "generated": True, "required": True},
    {"path": "input.json", "owner": "hand", "generated": False, "required": False}]}


def run(steps, manifest=MAN):
    w = AW.Writer(ROOT, os.path.join(ROOT, "manifest.json"), fence_dir=ROOT + "-fence",
                  run_id="test-run", lease=60)
    try:
        w.acquire()
    except AW.FenceHeld as e:
        return AW.EXIT_FENCE, {"fence_refused": str(e)}
    rc = 0
    try:
        for name, fn in steps:
            w.run_step(name, fn)
    except Exception as e:
        rc = 4
        w.record["violations"].append({"kind": "step-failed", "error": repr(e)[:200]})
    code = w.finalise(rc)
    w.release()
    w.record["exit_code"] = code
    return code, w.record


def write(f, body='{"v":1}'):
    return lambda: open(os.path.join(ROOT, f), "w").write(body)


out = {}

# 1 clean
make(MAN)
code, rec = run([("step_a", write("a.json")), ("step_b", write("b.json"))])
out["clean"] = {"exit_code": code, "violations": rec["violations"]}

# 2 competing writer: a live fence held by another run
make(MAN)
os.makedirs(ROOT + "-fence")
json.dump({"run_id": "other-run", "token": "t" * 64, "pid": os.getpid(), "started": time.time(),
           "expires": time.time() + 600}, open(ROOT + "-fence/active.json", "w"))
code, rec = run([("step_a", write("a.json"))])
out["competing_writer"] = {"exit_code": code, "refused": rec.get("fence_refused", "")[:80]}

# 3 stale token: dead pid, expired
make(MAN)
os.makedirs(ROOT + "-fence")
json.dump({"run_id": "dead-run", "token": "s" * 64, "pid": 999999, "started": 0,
           "expires": 0}, open(ROOT + "-fence/active.json", "w"))
code, rec = run([("step_a", write("a.json"))])
out["stale_token"] = {"exit_code": code, "takeovers": rec.get("fence_takeovers")}

# 4 unauthorized write: step_a writes b.json, owned by step_b
make(MAN)
code, rec = run([("step_a", write("a.json")), ("step_a", write("b.json"))])
out["unauthorized_write"] = {"exit_code": code, "violations": rec["violations"]}

# 5 undeclared modification: a file the manifest does not know appears
make(MAN)
code, rec = run([("step_a", write("a.json")), ("step_a", write("surprise.json"))])
out["undeclared_modification"] = {"exit_code": code, "violations": rec["violations"]}

# 6 declared output deleted
make(MAN)
code, rec = run([("step_a", write("a.json")), ("step_b", lambda: os.remove(os.path.join(ROOT, "b.json")))])
out["deletion"] = {"exit_code": code, "missing": rec["missing_declared"], "violations": rec["violations"]}

expect = {"clean": 0, "competing_writer": 10, "stale_token": 0, "unauthorized_write": 11,
          "undeclared_modification": 12, "deletion": 13}
out["expected"] = expect
out["as_expected"] = all(out[k]["exit_code"] == v for k, v in expect.items())
out["exit_code"] = 0 if out["as_expected"] else 1
json.dump(out, open(os.path.join(HERE, "test_writer.json"), "w"), indent=1)
print(json.dumps(out, indent=1)[:1600])
sys.exit(out["exit_code"])

#!/usr/bin/env python3
"""Phase 2E prerequisites R01/R02 — the authorized writer on an isolated fixture.

R01 — the governed population is reconciled RECURSIVELY: a file created at depth, an
existing undeclared file modified, and an existing undeclared file deleted are each one
undeclared modification (12). Phase 2D only compared a top-level directory listing and
missed all three (P2D-R01).
R02 — the token is checked AT COMMIT: a writer superseded after its lease expired cannot
commit its output (14) and the successor's output survives (P2D-R02).

Never touches the board: every case runs on a throwaway fixture repo in /tmp.
"""
import json, os, shutil, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "pipeline"))
import authorized_writer as AW

ROOT = "/tmp/cass-2e-writer-fixture"
FENCE = ROOT + "-fence"

MAN = {"outputs": [
    {"path": "a.json", "owner": "step_a", "generated": True, "required": True},
    {"path": "b.json", "owner": "step_b", "generated": True, "required": True},
    {"path": "input.json", "owner": "hand", "generated": False, "required": False}]}


def make():
    shutil.rmtree(ROOT, ignore_errors=True)
    shutil.rmtree(FENCE, ignore_errors=True)
    for d in ("", "notes", "deep/nested"):
        os.makedirs(os.path.join(ROOT, d), exist_ok=True)
    open(os.path.join(ROOT, "a.json"), "w").write('{"v":0}')
    open(os.path.join(ROOT, "b.json"), "w").write('{"v":0}')
    open(os.path.join(ROOT, "notes", "keep.txt"), "w").write("existing undeclared file\n")
    open(os.path.join(ROOT, "deep", "nested", "deep.txt"), "w").write("existing undeclared file\n")
    json.dump(MAN, open(os.path.join(ROOT, "manifest.json"), "w"))
    return ROOT


def run(steps, run_id="test-run", lease=60):
    w = AW.Writer(ROOT, os.path.join(ROOT, "manifest.json"), fence_dir=FENCE,
                  run_id=run_id, lease=lease)
    try:
        w.acquire()
    except AW.FenceHeld as e:
        return AW.EXIT_FENCE, {"fence_refused": str(e)}
    rc = 0
    try:
        for name, fn in steps:
            w.run_step(name, lambda fn=fn: fn(w))
    except AW.TokenLost as e:
        w.lost = True
        w.record["violations"].append({"kind": "token-lost", "error": str(e)[:160]})
        rc = AW.EXIT_TOKEN_LOST
    except Exception as e:
        rc = 4
        w.record["violations"].append({"kind": "step-failed", "error": repr(e)[:200]})
    code = w.finalise(rc)
    w.release()
    w.record["exit_code"] = code
    return code, w.record


def write(rel, body='{"v":1}'):
    return lambda w: open(os.path.join(w.work, rel), "w").write(body)


out = {}

# ---- R01: recursive reconciliation --------------------------------------------------
make()
code, rec = run([("step_a", write("a.json")), ("step_b", write("b.json"))])
out["clean"] = {"exit_code": code, "violations": rec["violations"]}

make()
code, rec = run([("step_a", write("a.json")), ("step_a", write("notes/new-file.txt"))])
out["nested_file_created"] = {"exit_code": code, "violations": rec["violations"]}

make()
code, rec = run([("step_a", write("a.json")),
                 ("step_a", lambda w: open(os.path.join(w.work, "notes/keep.txt"), "a").write("x"))])
out["existing_undeclared_modified"] = {"exit_code": code, "violations": rec["violations"]}

make()
code, rec = run([("step_a", write("a.json")),
                 ("step_a", lambda w: os.remove(os.path.join(w.work, "deep/nested/deep.txt")))])
out["existing_undeclared_deleted"] = {"exit_code": code, "violations": rec["violations"]}

make()
code, rec = run([("step_a", write("a.json")), ("step_a", write("b.json"))])
out["unauthorized_write"] = {"exit_code": code, "violations": rec["violations"]}

make()
code, rec = run([("step_a", write("a.json")), ("step_a", write("surprise.json"))])
out["undeclared_created_top_level"] = {"exit_code": code, "violations": rec["violations"]}

make()
code, rec = run([("step_a", write("a.json")),
                 ("step_b", lambda w: os.remove(os.path.join(w.work, "b.json")))])
out["declared_output_deleted"] = {"exit_code": code, "missing": rec.get("missing_declared")}

# ---- fence -------------------------------------------------------------------------
make()
os.makedirs(FENCE)
json.dump({"run_id": "other-run", "token": "t" * 64, "epoch": 1, "pid": os.getpid(),
           "started": time.time(), "expires": time.time() + 600}, open(FENCE + "/active.json", "w"))
code, rec = run([("step_a", write("a.json"))])
out["competing_writer"] = {"exit_code": code, "refused": rec.get("fence_refused", "")[:90]}

make()
os.makedirs(FENCE)
json.dump({"run_id": "dead-run", "token": "s" * 64, "epoch": 4, "pid": 999999,
           "started": 0, "expires": 0}, open(FENCE + "/active.json", "w"))
code, rec = run([("step_a", write("a.json"))])
out["stale_token_taken_over"] = {"exit_code": code, "takeovers": rec.get("fence_takeovers"),
                                 "epoch": rec.get("epoch")}

# ---- R02: token enforced at commit --------------------------------------------------
make()
A = AW.Writer(ROOT, os.path.join(ROOT, "manifest.json"), fence_dir=FENCE,
              run_id="writer-A", lease=0.05)
A.acquire()
A.run_step("step_a", lambda: open(os.path.join(A.work, "a.json"), "w").write('{"v":"A"}'))
time.sleep(0.2)
B = AW.Writer(ROOT, os.path.join(ROOT, "manifest.json"), fence_dir=FENCE,
              run_id="writer-B", lease=60)
B.acquire()
B.run_step("step_b", lambda: open(os.path.join(B.work, "b.json"), "w").write('{"v":"B"}'))
try:
    A.run_step("step_a", lambda: open(os.path.join(A.work, "a.json"), "w").write('{"v":"A2"}'))
    a_code = AW.EXIT_OK
except AW.TokenLost:
    a_code = AW.EXIT_TOKEN_LOST
a_final = A.finalise(a_code)
b_after = open(os.path.join(ROOT, "b.json")).read()
a_in_repo = open(os.path.join(ROOT, "a.json")).read()
out["stale_writer_commit_refused"] = {
    "stale_writer_exit_code": a_final, "successor_exit_code": B.finalise(0),
    "successor_output_intact": b_after == '{"v":"B"}',
    "stale_output_not_committed": a_in_repo != '{"v":"A2"}',
    "takeovers_recorded_by_successor": B.record.get("fence_takeovers")}
B.release()
A.release()

expect = {"clean": 0, "nested_file_created": 12, "existing_undeclared_modified": 12,
          "existing_undeclared_deleted": 12, "unauthorized_write": 11,
          "undeclared_created_top_level": 12, "declared_output_deleted": 13,
          "competing_writer": 10, "stale_token_taken_over": 0}
for k, v in expect.items():
    out[k]["as_expected"] = out[k]["exit_code"] == v
out["expected"] = expect
extra_ok = (out["stale_writer_commit_refused"]["stale_writer_exit_code"] == AW.EXIT_TOKEN_LOST
            and out["stale_writer_commit_refused"]["successor_output_intact"]
            and out["stale_writer_commit_refused"]["stale_output_not_committed"])
out["stale_writer_commit_refused"]["as_expected"] = extra_ok
out["as_expected"] = all(out[k].get("as_expected") for k in list(expect) + ["stale_writer_commit_refused"])
out["exit_code"] = 0 if out["as_expected"] else 1
json.dump(out, open(os.path.join(HERE, "test_writer.json"), "w"), indent=1)
print(json.dumps({k: (v if not isinstance(v, dict) else {kk: vv for kk, vv in v.items() if kk != "violations"})
                  for k, v in out.items()}, indent=1)[:2500])
sys.exit(out["exit_code"])

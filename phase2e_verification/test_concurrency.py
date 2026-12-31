#!/usr/bin/env python3
"""Phase 2E — real concurrent acquisition (R02a) and real stale-writer fault injection.

Not simulated in one process: eight separate OS processes call Writer.acquire() on the
same fence at the same instant; exactly one may win, the other seven must be refused with
FenceHeld (10). Then a real stale writer: process A acquires with a 1 s lease and stalls;
process B starts after the lease expires, takes over and commits its output; A wakes and
tries to commit — it must be refused at commit (14) and B's committed output must survive,
byte for byte.
"""
import json, multiprocessing as mp, os, shutil, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "pipeline"))
import authorized_writer as AW

BASE = "/tmp/cass-2e-concurrency"
MAN = {"outputs": [
    {"path": "a.json", "owner": "step_a", "generated": True, "required": True},
    {"path": "b.json", "owner": "step_b", "generated": True, "required": True}]}


def fixture():
    shutil.rmtree(BASE, ignore_errors=True)
    root, fence = os.path.join(BASE, "repo"), os.path.join(BASE, ".cass-fence")
    os.makedirs(root)
    open(os.path.join(root, "a.json"), "w").write('{"v":0}')
    open(os.path.join(root, "b.json"), "w").write('{"v":0}')
    json.dump(MAN, open(os.path.join(root, "manifest.json"), "w"))
    return root, fence


def race_worker(i, root, fence, barrier, q):
    barrier.wait()
    w = AW.Writer(root, os.path.join(root, "manifest.json"), fence_dir=fence,
                  run_id="racer-%d" % i, lease=5)
    try:
        w.acquire()
    except AW.FenceHeld as e:
        q.put({"i": i, "acquired": False, "refused": str(e)[:60]})
        return
    time.sleep(1.0)
    held = w.token_is_current()
    w.release()
    q.put({"i": i, "acquired": True, "held_after_1s": held})


def stale_A(root, fence, q):
    w = AW.Writer(root, os.path.join(root, "manifest.json"), fence_dir=fence,
                  run_id="stale-A", lease=1.0)
    w.acquire()

    def long_step():
        # the writer is INSIDE a step when its lease expires and a successor takes over;
        # it then reaches the commit and the token check there must refuse it (R02)
        time.sleep(2.5)
        open(os.path.join(w.work, "a.json"), "w").write('{"v":"A-stale"}')
        return 0

    try:
        w.run_step("step_a", long_step)
        q.put({"exit": w.finalise(0), "violations": w.record["violations"],
               "commit": w.record["steps"][-1].get("commit") if w.record["steps"] else None})
    except AW.TokenLost as e:
        q.put({"exit": w.finalise(AW.EXIT_TOKEN_LOST), "violations": w.record["violations"],
               "token_lost": str(e)[:120]})


out = {}

# ---- race ---------------------------------------------------------------------------
root, fence = fixture()
n = 8
barrier = mp.Barrier(n)
q0 = mp.Queue()
procs = [mp.Process(target=race_worker, args=(i, root, fence, barrier, q0)) for i in range(n)]
for pr in procs:
    pr.start()
results = [q0.get(timeout=60) for _ in range(n)]
for pr in procs:
    pr.join(timeout=30)
winners = [r for r in results if r["acquired"]]
out["concurrent_acquisition"] = {"racers": n, "winners": len(winners),
                                 "winner_held_token": all(r.get("held_after_1s") for r in winners),
                                 "refused": sum(1 for r in results if not r["acquired"])}

# ---- stale writer, real processes ---------------------------------------------------
root, fence = fixture()
q = mp.Queue()
pa = mp.Process(target=stale_A, args=(root, fence, q))
pa.start()
time.sleep(1.8)                        # A's lease (1 s) has expired; A is still alive
B = AW.Writer(root, os.path.join(root, "manifest.json"), fence_dir=fence,
              run_id="successor-B", lease=60)
B.acquire()
took = B.record["fence_takeovers"]
B.run_step("step_b", lambda: open(os.path.join(B.work, "b.json"), "w").write('{"v":"B-successor"}'))
b_code = B.finalise(0)
pa.join(timeout=30)
qa = q.get(timeout=5)
b_bytes = open(os.path.join(root, "b.json")).read()
a_bytes = open(os.path.join(root, "a.json")).read()
B.release()
out["stale_writer_fault_injection"] = {
    "successor_takeover_records": took,
    "successor_exit_code": b_code,
    "successor_output_bytes": b_bytes,
    "successor_output_intact": b_bytes == '{"v":"B-successor"}',
    "stale_writer_exit_code": qa["exit"],
    "stale_writer_violations": qa["violations"],
    "stale_output_committed": a_bytes == '{"v":"A-stale"}',
    "stale_writer_token_lost": qa.get("token_lost"),
    "stale_writer_commit_decision": qa.get("commit"),
}

r1 = out["concurrent_acquisition"]
out["as_expected"] = (r1["winners"] == 1 and r1["refused"] == n - 1 and r1["winner_held_token"]
                      and out["stale_writer_fault_injection"]["successor_exit_code"] == 0
                      and out["stale_writer_fault_injection"]["successor_output_intact"]
                      and out["stale_writer_fault_injection"]["stale_writer_exit_code"] == 14
                      and not out["stale_writer_fault_injection"]["stale_output_committed"])
out["exit_code"] = 0 if out["as_expected"] else 1
json.dump(out, open(os.path.join(HERE, "test_concurrency.json"), "w"), indent=1)
print(json.dumps(out, indent=1)[:2500])
sys.exit(out["exit_code"])

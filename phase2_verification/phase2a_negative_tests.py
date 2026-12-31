#!/usr/bin/env python3
"""Phase 2A negative tests: same-size mutation, mtime-preserving mutation, membership change.

Runs on a throwaway copy of /space (never /space itself).
"""
import json, os, shutil, subprocess, sys, hashlib, tempfile

MAN = sys.argv[1] if len(sys.argv) > 1 else None
SRC = "/space"
COLLECTIONS = ["journal", "mget_ledger", "absorption", "prediction", "repression_event", "legitimation_event",
               "relief_capacity", "turning_pressure"]

def run(args):
    r = subprocess.run([sys.executable, "/tmp/p2/phase2_verification/snapshot_store.py"] + args,
                       capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr

def setup():
    d = tempfile.mkdtemp(prefix="p2a_space_")
    for c in COLLECTIONS:
        shutil.copytree(os.path.join(SRC, c), os.path.join(d, c))
    return d

out = {}
copy = setup()
rc, so, se = run(["--verify", MAN, "--space", copy])
out["baseline_copy"] = {"rc": rc, "ok": rc == 0}
if rc != 0: print(so[:2000])

def target(coll):
    root = os.path.join(copy, coll)
    for dp, dn, fn in os.walk(root):
        dn.sort()
        for f in sorted(fn):
            if not f.startswith("."):
                return os.path.join(dp, f)

# 1. same-size mutation preserving mtime
p = target("prediction")
st = os.stat(p); orig = open(p, "rb").read()
board = bytearray(orig); board[-1] = board[-1] ^ 0x01
open(p, "wb").write(bytes(board)); os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
rc, so, _ = run(["--verify", MAN, "--space", copy])
out["same_size_mtime_preserved"] = {"rc": rc, "detected": rc != 0,
    "same_size": len(board) == len(orig), "mtime_unchanged": os.stat(p).st_mtime_ns == st.st_mtime_ns,
    "finding": json.loads(so)["findings"][:1] if so.strip().startswith("{") else so[:200]}
open(p, "wb").write(orig); os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))

# 2. membership change: add one file to a collection
addp = os.path.join(copy, "legitimation_event", "2026-12-31-p2a-unregistered-probe.json")
open(addp, "w").write('{"probe": true}\n')
rc, so, _ = run(["--verify", MAN, "--space", copy])
out["membership_added"] = {"rc": rc, "detected": rc != 0,
    "finding": json.loads(so)["findings"][:1] if so.strip().startswith("{") else so[:200]}
os.remove(addp)

# 3. membership change: remove one file
q = target("repression_event"); saved = open(q, "rb").read(); os.remove(q)
rc, so, _ = run(["--verify", MAN, "--space", copy])
out["membership_removed"] = {"rc": rc, "detected": rc != 0,
    "finding": json.loads(so)["findings"][:1] if so.strip().startswith("{") else so[:200]}
open(q, "wb").write(saved)

# 4. restore from content-addressed store: rebuild a mutated file from objects
d = hashlib.sha256(orig).hexdigest()
op = "/rool-drive/CASS-Pipeline-Snapshots/objects/%s/%s" % (d[:2], d)
out["restore_from_store"] = {"object_present": os.path.isfile(op),
    "restored_identical": os.path.isfile(op) and open(op, "rb").read() == orig}

# 5. clean again
rc, so, _ = run(["--verify", MAN, "--space", copy])
out["after_restore"] = {"rc": rc, "ok": rc == 0}
shutil.rmtree(copy)
json.dump(out, open("/tmp/p2/phase2_verification/phase2a_negative_tests.json", "w"), indent=1)
print(json.dumps(out, indent=1)[:3000])

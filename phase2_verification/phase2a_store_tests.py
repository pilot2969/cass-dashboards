#!/usr/bin/env python3
"""Phase 2A v1.1 — object-store integrity tests (on a /tmp copy of the store; the real store is never touched)."""
import json, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import snapshot_store as S

def main(manifest, store):
    res = {}
    tmp = tempfile.mkdtemp(prefix="storetest-")
    try:
        tstore = os.path.join(tmp, "store")
        shutil.copytree(store, tstore)
        # baseline
        r = S.verify_store(manifest, tstore); res["baseline"] = {"ok": r["ok"], "objects": r["distinct_objects"]}
        man = json.load(open(manifest))
        # pick an object holding a prediction file's bytes
        k = sorted(man["collections"]["prediction"]["per_file_sha256"])[0]
        d = man["collections"]["prediction"]["per_file_sha256"][k]
        p = os.path.join(tstore, "objects", d[:2], d)
        b = open(p, "rb").read()
        # 1. same-size corruption, mtime preserved
        m = bytearray(b); m[-1] ^= 0x01
        os.utime(p, (os.path.getmtime(p), os.path.getmtime(p)))
        st = os.stat(p); open(p, "wb").write(bytes(m)); os.utime(p, (st.st_atime, st.st_mtime))
        r = S.verify_store(manifest, tstore)
        res["same_size_corrupt"] = {"detected": not r["ok"], "corrupt": len(r["corrupt"]),
                                    "same_size": os.path.getsize(p) == len(b)}
        shutil.copy(os.path.join(store, "objects", d[:2], d), p)
        # 2. object deleted
        os.remove(p)
        r = S.verify_store(manifest, tstore)
        res["object_deleted"] = {"detected": not r["ok"], "missing": len(r["missing"])}
        shutil.copy(os.path.join(store, "objects", d[:2], d), p)
        # 3. clean again
        r = S.verify_store(manifest, tstore); res["after_restore"] = {"ok": r["ok"]}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    only = all([res["baseline"]["ok"], res["same_size_corrupt"]["detected"],
                res["object_deleted"]["detected"], res["after_restore"]["ok"]])
    res["all_expected"] = only
    json.dump(res, open(os.path.join(HERE, "phase2a_store_tests.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))
    return 0 if only else 1

if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))

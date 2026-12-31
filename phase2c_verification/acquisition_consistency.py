#!/usr/bin/env python3
"""CASS-PIPE-001 Phase 2C preconditions — R02: consistent snapshot ACQUISITION.

Phase 2A showed that a mutation AFTER a snapshot is detected. This shows that a mutation
DURING acquisition is detected too: capture reads each source file, stores its bytes, and
then re-reads the source and compares. If the source changed underneath the capture, the
acquisition is reported INCONSISTENT and the run is marked status=inconsistent (never
authoritative).

Modes:
  --check=/space        run against the live tree (read-only)
  --negative            run against a /tmp copy where one file is changed mid-acquisition,
                        to show the check fires
"""
import hashlib, json, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "phase2_verification"))
import snapshot_store as S

def acquire(space, store, label, mutate_mid=None):
    """Capture each collection, then re-read the source; a digest that differs means the
    acquisition was not consistent."""
    runs = os.path.join(store, "runs", label)
    os.makedirs(runs, exist_ok=True)
    man = {"version": "1.2", "status": "acquiring", "label": label, "space_root": space,
           "collections": {}, "acquisition_check": {}}
    captured = {}
    for c in S.COLLECTIONS:
        root = os.path.join(space, c)
        if not os.path.isdir(root): continue
        rec = S.capture_collection(store, root)
        man["collections"][c] = rec
        captured[c] = rec["per_file_sha256"]
    if mutate_mid: mutate_mid(space)
    # re-read every captured file and compare with what the capture recorded
    inconsistent, checked = [], 0
    for c, per in captured.items():
        root = os.path.join(space, c)
        now = {rel: S.sha(open(p, "rb").read()) for rel, p in S.walk(root)}
        for rel, d in per.items():
            checked += 1
            if now.get(rel) != d: inconsistent.append({"collection": c, "file": rel})
        for rel in set(now) - set(per): inconsistent.append({"collection": c, "file": rel, "change": "appeared"})
        for rel in set(per) - set(now): inconsistent.append({"collection": c, "file": rel, "change": "vanished"})
    man["acquisition_check"] = {"files_checked": checked, "inconsistent": inconsistent[:20],
                                "inconsistent_count": len(inconsistent),
                                "consistent": len(inconsistent) == 0}
    man["status"] = "captured-complete" if len(inconsistent) == 0 else "INCONSISTENT"
    json.dump(man, open(os.path.join(runs, "manifest.json"), "w"), indent=1, sort_keys=True)
    return runs, man

def main():
    neg = "--negative" in sys.argv
    out = json.load(open(os.path.join(HERE, "acquisition_consistency.json"))) if os.path.exists(os.path.join(HERE, "acquisition_consistency.json")) else {}
    if not neg:
        store = "/rool-drive/CASS-Pipeline-Snapshots"
        runs, man = acquire("/space", store, "20261231T-acq-check-1")
        r1 = {"run": os.path.basename(runs), "status": man["status"], **man["acquisition_check"]}
        v = S.verify(os.path.join(runs, "manifest.json"), "/space")
        r1["verify_ok"] = v["ok"]
        out["live_acquisition"] = r1
        print(json.dumps(r1, indent=1)[:600])
    else:
        tmp = tempfile.mkdtemp(prefix="acqneg-")
        sp = os.path.join(tmp, "space"); store = os.path.join(tmp, "store")
        for c in S.COLLECTIONS:
            src = os.path.join("/space", c)
            if os.path.isdir(src): shutil.copytree(src, os.path.join(sp, c))
        victim = None
        for rel, p in S.walk(os.path.join(sp, "turning_pressure"))[:1] or S.walk(os.path.join(sp, "relief_capacity"))[:1]:
            victim = p
        def mutate(space):
            b = open(victim, "rb").read()
            open(victim, "wb").write(b + b" ")   # changed mid-acquisition
        runs, man = acquire(sp, store, "neg", mutate_mid=mutate)
        out["negative_control"] = {"status": man["status"],
                                   "inconsistent_count": man["acquisition_check"]["inconsistent_count"],
                                   "detected": man["status"] == "INCONSISTENT"}
        print(json.dumps(out["negative_control"], indent=1))
        shutil.rmtree(tmp, ignore_errors=True)
    json.dump(out, open(os.path.join(HERE, "acquisition_consistency.json"), "w"), indent=1)
    return 0

if __name__ == "__main__":
    sys.exit(main())

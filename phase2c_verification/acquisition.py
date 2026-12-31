#!/usr/bin/env python3
"""CASS-PIPE-001 Phase 2C — acquisition (v2), correcting P2C-P01 and P2C-P02.

v1 skipped a required collection that was absent (`if not os.path.isdir(root): continue`)
and returned exit code 0 even when the acquisition was INCONSISTENT. Both are fail-open.

v2:
  - REQUIRED is an explicit list. A required collection that is absent, empty, or missing
    members against a pinned expected membership is a defect of the run.
  - status is `captured-complete` ONLY when membership is complete and the re-read
    agrees with the capture. Any defect sets a non-complete status.
  - the process exit code is 0 only for captured-complete; otherwise 2.
  - the reason list is written into the manifest so the failing condition is named.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "phase2_verification"))
import snapshot_store as S

REQUIRED = list(S.COLLECTIONS)
EXIT_CAPTURED = 0
EXIT_INCOMPLETE = 2


def acquire(space, store, label, required=REQUIRED, expected_membership=None, mutate_mid=None):
    runs = os.path.join(store, "runs", label)
    os.makedirs(runs, exist_ok=True)
    man = {"version": "2.0", "status": "acquiring", "label": label, "space_root": space,
           "required": list(required), "collections": {}, "membership_defects": [],
           "acquisition_check": {}, "reasons": []}
    captured, empty = {}, []
    for c in required:
        root = os.path.join(space, c)
        if not os.path.isdir(root):
            man["membership_defects"].append({"collection": c, "defect": "absent"})
            continue
        rec = S.capture_collection(store, root)
        man["collections"][c] = rec
        captured[c] = rec["per_file_sha256"]
        if rec["files"] == 0:
            empty.append(c)
            man["membership_defects"].append({"collection": c, "defect": "empty-required"})
    if expected_membership:
        for c in required:
            exp = set(expected_membership.get(c, []))
            got = set(captured.get(c, {}))
            for rel in sorted(exp - got):
                man["membership_defects"].append({"collection": c, "defect": "member-missing", "file": rel})
            for rel in sorted(got - exp):
                man["membership_defects"].append({"collection": c, "defect": "member-unexpected", "file": rel})
    if mutate_mid:
        mutate_mid(space)
    inconsistent, checked = [], 0
    for c, per in captured.items():
        root = os.path.join(space, c)
        now = {rel: S.sha(open(p, "rb").read()) for rel, p in S.walk(root)}
        for rel, d in per.items():
            checked += 1
            if now.get(rel) != d:
                inconsistent.append({"collection": c, "file": rel})
        for rel in set(now) - set(per):
            inconsistent.append({"collection": c, "file": rel, "change": "appeared"})
        for rel in set(per) - set(now):
            inconsistent.append({"collection": c, "file": rel, "change": "vanished"})
    man["acquisition_check"] = {"files_checked": checked, "inconsistent": inconsistent[:20],
                                "inconsistent_count": len(inconsistent),
                                "consistent": len(inconsistent) == 0}
    if man["membership_defects"]:
        absent = [d["collection"] for d in man["membership_defects"] if d["defect"] == "absent"]
        man["reasons"].append("membership defects: %d (absent collections: %s)"
                              % (len(man["membership_defects"]), ",".join(absent) or "none"))
    if inconsistent:
        man["reasons"].append("acquisition inconsistent: %d file(s) changed under the capture" % len(inconsistent))
    man["status"] = "captured-complete" if not man["reasons"] else (
        "INCONSISTENT" if inconsistent else "MEMBERSHIP-DEFECT")
    json.dump(man, open(os.path.join(runs, "manifest.json"), "w"), indent=1, sort_keys=True)
    return runs, man


def exit_code(man):
    return EXIT_CAPTURED if man["status"] == "captured-complete" else EXIT_INCOMPLETE

#!/usr/bin/env python3
"""P2C-P01 / P2C-P02 tests: acquisition must fail closed.

Synthetic /tmp spaces only; nothing touches /space or the store.
Each case declares the expected status and exit code; a case passes only if both hold.
"""
import json, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acquisition as A

REQ = ["journal", "prediction"]


def make_space(tmp):
    sp = os.path.join(tmp, "space")
    for c, n in (("journal", 3), ("prediction", 2)):
        os.makedirs(os.path.join(sp, c))
        for i in range(n):
            open(os.path.join(sp, c, "f%d.json" % i), "w").write('{"i":%d}' % i)
    return sp


def run(case, setup, expected_status, expected_rc, expected_reason):
    tmp = tempfile.mkdtemp(prefix="acqtest-")
    try:
        sp = make_space(tmp)
        store = os.path.join(tmp, "store")
        setup(sp)
        expected_membership = None
        if case == "incomplete_membership":
            expected_membership = {"journal": ["f0.json", "f1.json", "f2.json", "f3.json"],
                                   "prediction": ["f0.json", "f1.json"]}
        runs, man = A.acquire(sp, store, "t", required=REQ,
                              expected_membership=expected_membership)
        rc = A.exit_code(man)
        ok = (man["status"] == expected_status and rc == expected_rc
              and expected_reason in " ".join(man["reasons"]))
        return {"status": man["status"], "exit_code": rc, "reasons": man["reasons"],
                "membership_defects": len(man["membership_defects"]),
                "inconsistent_count": man["acquisition_check"]["inconsistent_count"],
                "expected_status": expected_status, "expected_exit_code": expected_rc,
                "as_expected": ok}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


CASES = {
    "baseline_complete": (lambda sp: None, "captured-complete", 0, ""),
    "absent_required_collections": (
        lambda sp: [shutil.rmtree(os.path.join(sp, c)) for c in REQ],
        "MEMBERSHIP-DEFECT", 2, "absent collections"),
    "one_required_collection_absent": (
        lambda sp: shutil.rmtree(os.path.join(sp, "prediction")),
        "MEMBERSHIP-DEFECT", 2, "absent collections"),
    "incomplete_membership": (
        lambda sp: os.remove(os.path.join(sp, "journal", "f2.json")),
        "MEMBERSHIP-DEFECT", 2, "membership defects"),
    "empty_required_collection": (
        lambda sp: [os.remove(os.path.join(sp, "prediction", f)) for f in os.listdir(os.path.join(sp, "prediction"))],
        "MEMBERSHIP-DEFECT", 2, "membership defects"),
    "inconsistent_acquisition": (
        lambda sp: None, "INCONSISTENT", 2, "acquisition inconsistent"),
}


def main():
    out = {}
    for name, (setup, st, rc, reason) in CASES.items():
        if name == "inconsistent_acquisition":
            tmp = tempfile.mkdtemp(prefix="acqtest-")
            try:
                sp = make_space(tmp); store = os.path.join(tmp, "store")
                victim = os.path.join(sp, "journal", "f0.json")
                runs, man = A.acquire(sp, store, "t", required=REQ,
                                      mutate_mid=lambda s: open(victim, "ab").write(b" "))
                out[name] = {"status": man["status"], "exit_code": A.exit_code(man),
                             "reasons": man["reasons"],
                             "inconsistent_count": man["acquisition_check"]["inconsistent_count"],
                             "expected_status": st, "expected_exit_code": rc,
                             "as_expected": man["status"] == st and A.exit_code(man) == rc and reason in " ".join(man["reasons"])}
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        else:
            out[name] = run(name, setup, st, rc, reason)
    out["_summary"] = {"cases": len(CASES),
                       "as_expected": sum(1 for k, v in out.items() if not k.startswith("_") and v["as_expected"])}
    json.dump(out, open(os.path.join(HERE, "acquisition_tests.json"), "w"), indent=1)
    print(json.dumps(out["_summary"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""P2C-R09 — corrected network accounting, reconciled against the recorded attempt log.

P2C review count: 87 enumerated, 8 attempted, 6 captured, 2 failed, 79 not attempted.
v2 reported 17 attempted because it counted the nine FRED series that the 2026-12-31 run
recorded as `not retried per series` as if each had been attempted. They were not: one
FRED probe (id=FYOINT) was attempted and timed out; the other nine were never requested.
The correction below re-derives the counts from the recorded entries themselves.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    base = json.load(open(os.path.join(HERE, "input_coverage.json")))   # the recorded 2026-12-31 run
    recs = base["network"]
    attempted, not_attempted, captured, failed = [], [], [], []
    for n in recs:
        note = n.get("note", "") or ""
        if "not retried per series" in note:
            not_attempted.append(n["url"])
        elif n.get("captured"):
            captured.append(n["url"]); attempted.append(n["url"])
        else:
            failed.append(n["url"]); attempted.append(n["url"])
    # the 75 Census URLs: 5 were requested (2023), 70 were not
    enum_census = 5 * 15
    not_attempted_total = len(not_attempted) + (enum_census - 5)
    v2 = json.load(open(os.path.join(HERE, "input_coverage_v2.json")))
    out = {
        "version": "3.0", "date": "2026-12-31", "producer": "phase2c_verification/input_coverage_v3.py",
        "basis": "the recorded 2026-12-31 attempt log (input_coverage.json); no new request was made",
        "counts": {
            "enumerated": 87,
            "attempted": len(attempted),
            "captured": len(captured),
            "failed": len(failed),
            "not_attempted": not_attempted_total,
            "check": len(attempted) + not_attempted_total == 87,
        },
        "reconciliation": {
            "v2_reported_attempted": v2["counts"]["attempted"],
            "error": "v1/v2 counted 9 FRED series recorded as 'not retried per series' as attempted-not-captured; they were never requested",
            "recorded_entries": len(recs),
            "recorded_entries_that_were_not_attempts": len(not_attempted),
            "fred_attempted": 1, "fred_captured": 0, "fred_not_attempted": 9,
            "nces_attempted": 2, "nces_captured": 2,
            "census_attempted": 5, "census_captured": 4, "census_not_attempted": 70,
        },
        "attempted_urls": sorted(attempted),
        "failed_urls": sorted(failed),
        "not_retried_fred_urls": sorted(not_attempted),
        "build_blocked": v2["build_blocked"],
    }
    json.dump(out, open(os.path.join(HERE, "input_coverage_v3.json"), "w"), indent=1)
    print(json.dumps(out["counts"], indent=1))
    print(json.dumps(out["reconciliation"], indent=1))
    return 0 if out["counts"]["check"] else 1


if __name__ == "__main__":
    sys.exit(main())

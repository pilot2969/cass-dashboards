#!/usr/bin/env python3
"""Record-level reconciliation: data.json predictions[] against /space/prediction.

Counts are not the test. Every card is keyed by basename and compared field by field.
Eligibility rule (as in reconcile_predictions.py, unchanged): every /space/prediction
card except those named in internal_cards.txt is eligible for the register.

usage: reconcile_records.py [--data PATH] [--space PATH] [--internal PATH] [--json OUT]
exit 0 = reconciled; exit 1 = record-level divergence found.
"""
import json, os, sys, glob

FIELDS = ("card_class", "resolution", "resolution_date", "window_closes",
          "grace_horizon", "grace_locked", "skill_eligible", "public_status",
          "status", "anchor_grade", "anchor_type", "anchor_source",
          "window_opens", "window_basis", "expiry_date", "expiry_basis",
          "tracking_state", "title", "statement", "date_made")

def arg(name, default):
    for a in sys.argv[1:]:
        if a.startswith("--" + name + "="):
            return a.split("=", 1)[1]
    return default

def expected_records(space, internal):
    names = set()
    if os.path.exists(internal):
        names = {l.strip() for l in open(internal) if l.strip()}
    out = {}
    for f in sorted(glob.glob(os.path.join(space, "*.json"))):
        b = os.path.basename(f)[:-5]
        if b.startswith(".") or b in names:
            continue
        out[b] = json.load(open(f))
    return out

def reconcile(data_path, space, internal):
    data = json.load(open(data_path))
    preds = data.get("predictions", [])
    exp = expected_records(space, internal)
    seen, dups = {}, []
    for p in preds:
        b = p.get("basename")
        if b in seen:
            dups.append(b)
        seen[b] = p
    missing = sorted(set(exp) - set(seen))
    unexpected = sorted(set(seen) - set(exp))
    altered = []
    for b in sorted(set(exp) & set(seen)):
        o, p = exp[b], seen[b]
        for k in FIELDS:
            if k in o and p.get(k) != o[k]:
                altered.append({"basename": b, "field": k, "data": p.get(k), "space": o[k]})
    return {"eligible_in_space": len(exp), "in_data": len(preds), "unique_in_data": len(seen),
            "duplicate_records": sorted(set(dups)), "missing_records": missing,
            "unexpected_records": unexpected, "altered_records": altered,
            "reconciled": not (dups or missing or unexpected or altered)}

if __name__ == "__main__":
    r = reconcile(arg("data", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")),
                  arg("space", "/space/prediction/"),
                  arg("internal", "internal_cards.txt"))
    out = arg("json", "")
    if out:
        json.dump(r, open(out, "w"), indent=1)
    print(f"eligible {r['eligible_in_space']} in_data {r['in_data']} unique {r['unique_in_data']} "
          f"missing {len(r['missing_records'])} unexpected {len(r['unexpected_records'])} "
          f"duplicate {len(r['duplicate_records'])} altered {len(r['altered_records'])}")
    sys.exit(0 if r["reconciled"] else 1)

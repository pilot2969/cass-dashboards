#!/usr/bin/env python3
"""Expected-producer-update check (Phase 1A item 6). Reads producer_declarations.json and
each producer's output stamp; emits a state per producer per producer_update_contract.json 1.0.
Reads output stamps, never file mtime (PIPE-R04)."""
import json, os, sys, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
def arg(n, d):
    for a in sys.argv[1:]:
        if a.startswith("--" + n + "="):
            return a.split("=", 1)[1]
    return d
DECL = arg("decl", os.path.join(HERE, "producer_declarations.json"))
OUT = arg("out", "")
today = datetime.date.fromisoformat(arg("today", "2026-12-31"))

def stamp(path):
    try:
        o = json.load(open(path))
        if not isinstance(o, dict): return None
    except Exception:
        return None
    cands = []
    if isinstance(o.get("meta"), dict):
        cands.append(o["meta"].get("generated"))
    for k in ("generated", "generated_at", "as_of", "date", "updated"):
        cands.append(o.get(k))
    for v in cands:
        if isinstance(v, str) and len(v) >= 10:
            try:
                return datetime.date.fromisoformat(v[:10])
            except ValueError:
                pass
    return None

doc = json.load(open(DECL))
res = []
for d in doc["producers"]:
    p = d["producer"]
    out_path = os.path.join(REPO, d["expected_outputs"][0]) if d.get("expected_outputs") else None
    st = stamp(out_path) if out_path and os.path.exists(out_path) else None
    if not d.get("active", True):
        if d.get("dormant_review_date"):
            exp = datetime.date.fromisoformat(d["dormant_review_date"])
            state = "DORMANT" if exp > today else "DORMANT_EXPIRED"
        else:
            state = "UNDECLARED"
        age = None
    elif st is None:
        state = "NO_STAMP"; age = None
    elif d.get("cadence_upper_bound_hours") is None:
        state = "PENDING_BOUND"; age = (today - st).days
    else:
        age = (today - st).days
        bound = d["cadence_upper_bound_hours"] / 24.0
        state = "CURRENT" if age <= bound else "DUE" if age <= bound * 1.5 else "LATE" if age <= bound * 2 else "FAILED"
    res.append({"producer": p, "state": state, "output_stamp": st.isoformat() if st else None,
                "age_days": age, "declared_bound_hours": d.get("cadence_upper_bound_hours")})
print(json.dumps(res, indent=1))
if OUT:
    json.dump({"today": today.isoformat(), "contract_version": "1.0", "results": res}, open(OUT, "w"), indent=1)

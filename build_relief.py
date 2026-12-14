#!/usr/bin/env python3
"""Section 2.6 — relief capacity, and the turning-pressure monitors.

Reads /space/relief_capacity (one row per institution x pressure, five
parameters plus ratchet and owns_outcome) and /space/turning_pressure (six
monitors, computed or judgement). Emits relief.json.

Rules printed with the numbers, same as 2.4a, 2.4c and 2.4d:
  - no composite, no score, no shading. Five heterogeneous parameters stay text;
  - ratchet is allowed to read negative, and does;
  - the rows whose institution is NOBODY are the finding, not a gap to fill;
  - nothing here feeds a leg.
"""
import json, os, glob, datetime

SPACE = "/space"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "relief.json")

REQ = ["institution", "pressure", "lever", "authority", "throughput",
       "incidence", "latency", "ratchet", "owns_outcome"]


def load(col):
    rows = []
    for p in sorted(glob.glob(os.path.join(SPACE, col, "*.json"))):
        if os.path.basename(p).startswith("."):
            continue
        with open(p) as f:
            b = json.load(f)
        b["_basename"] = os.path.basename(p)[:-5]
        rows.append(b)
    return rows


relief = load("relief_capacity")
pressure = load("turning_pressure")

for r in relief:
    missing = [k for k in REQ if k not in r]
    if missing:
        raise SystemExit("relief row %s missing %s" % (r["_basename"], missing))
    if r["ratchet"] not in ("negative", "neutral", "positive"):
        raise SystemExit("bad ratchet on %s" % r["_basename"])
for p in pressure:
    if p["kind"] not in ("computed", "judgement"):
        raise SystemExit("bad kind on %s" % p["_basename"])
    for k in ("reading", "falsifier", "counterexample"):
        if not p.get(k):
            raise SystemExit("%s missing %s" % (p["_basename"], k))

owned = [r for r in relief if r["institution"] != "NOBODY"]
unclaimed = [r for r in relief if r["institution"] == "NOBODY"]
if not unclaimed:
    raise SystemExit("no unclaimed pressure rows — the panel's finding is gone")

out = {
    "generated": max(r.get("_verified", "2026-12-14") for r in relief)[:10],
    "relief": relief,
    "pressure": pressure,
    "counts": {
        "rows": len(relief),
        "owned": len(owned),
        "unclaimed": len(unclaimed),
        "negative_ratchet": len([r for r in owned if r["ratchet"] == "negative"]),
        "computed": len([p for p in pressure if p["kind"] == "computed"]),
        "judgement": len([p for p in pressure if p["kind"] == "judgement"]),
    },
    "composite": None,   # never populated; relief.composite gate asserts this
}

with open(OUT, "w") as f:
    json.dump(out, f, indent=1, ensure_ascii=False)

c = out["counts"]
print("relief.json: %d rows (%d owned, %d unclaimed), %d negative ratchet, %d monitors"
      % (c["rows"], c["owned"], c["unclaimed"], c["negative_ratchet"], len(pressure)))

#!/usr/bin/env python3
"""P2C-P03 / P2C-P04 correction — network accounting and the blocked-build inventory.

v1 counted every enumerated URL as `network_attempted` (17) and blocked only "raw FRED".
Two defects: the count conflated ENUMERATED URLs with ATTEMPTED requests, and missing
Census responses were not in the blocked-build inventory.

v2 does not connect to anything (Phase 2C prohibits live source access). It derives the
enumerated URL set from the builders' source, joins it with the recorded outcome of the
one attempt run (2026-12-31), and reports four separate counts:
  enumerated / attempted / captured / not-attempted
and builds `build_blocked` from every builder whose raw-fetch path depends on an
uncaptured response.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

FRED_IDS = ["FYOINT", "GDP", "MEHOINUSA646N", "MORTGAGE30US", "RRVRUSQ156N", "QUSHAM770A",
            "CUSR0000SEHA", "DCOILBRENTEU", "GASREGW", "GASDESW"]
ACS_TABLES = ["B25064", "B25119", "B25070", "B25003", "B25071"]
ACS_YEARS = list(range(2010, 2025))

CAVEAT = ("No live source access was made in this correction (Phase 2C prohibits it). "
          "Attempt outcomes are those recorded by the 2026-12-31 coverage run.")


def main():
    base = json.load(open(os.path.join(HERE, "input_coverage.json")))
    recorded = {n["url"]: n for n in base["network"]}

    enumerated = []
    for sid in FRED_IDS:
        enumerated.append({"source": "FRED", "url": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=%s" % sid,
                           "builder": "build_debt_service.py" if sid in ("FYOINT", "GDP") else
                           "build_m_flow.py / build_housing.py"})
    for u in sorted(re.findall(r'https://nces\.ed\.gov/[^"\s]+',
                               open(os.path.join(REPO, "build_leg2.py")).read() +
                               open(os.path.join(REPO, "build_housing.py")).read())):
        enumerated.append({"source": "NCES", "url": u, "builder": "build_leg2.py"})
    for y in ACS_YEARS:
        for t in ACS_TABLES:
            enumerated.append({"source": "Census ACS", "builder": "build_housing.py",
                               "url": "https://data.census.gov/api/access/data/table?g=010XX00US&id=ACSDT1Y%d.%s" % (y, t),
                               "year": y, "table": t})

    for e in enumerated:
        r = recorded.get(e["url"])
        if r is None:
            e["outcome"] = "not-attempted"
        elif r.get("captured"):
            e.update({"outcome": "captured", "http_status": r.get("http_status"),
                      "bytes": r.get("bytes"), "sha256": r.get("sha256")})
        else:
            e.update({"outcome": "attempted-not-captured", "note": r.get("note")})

    def cnt(**kw):
        return sum(1 for e in enumerated if all(e.get(k) == v for k, v in kw.items()))

    # ---- blocked-build inventory: a builder whose raw-fetch path has an uncaptured input
    blocked = []
    for b in ["build_debt_service.py", "build_m_flow.py", "build_housing.py"]:
        mine = [e for e in enumerated if b in e["builder"] and e["outcome"] != "captured"]
        if not mine:
            continue
        blocked.append({
            "builder": b,
            "blocked_for_raw_response": True,
            "uncaptured_inputs": len(mine),
            "sources": sorted({e["source"] for e in mine}),
            "by_source": {s: sum(1 for e in mine if e["source"] == s) for s in sorted({e["source"] for e in mine})},
            "effect": "a --fetch rebuild is BLOCKED; this build fails, it does not substitute or interpolate a raw value",
            "cache_fed_build_blocked": False,
            "cache_input": "the builder's committed cache (digested, in the input bundle) is the effective input offline",
        })
    # builders with no network path at all
    for b in ["build_leg2.py"]:
        mine = [e for e in enumerated if e["builder"] == b and e["outcome"] != "captured"]
        if not mine:
            blocked.append({"builder": b, "blocked_for_raw_response": False,
                            "uncaptured_inputs": 0, "sources": [],
                            "effect": "raw path fully captured (NCES 2/2); cache-fed and raw-captured builds both available",
                            "cache_fed_build_blocked": False})

    census_missing = [e for e in enumerated if e["source"] == "Census ACS" and e["outcome"] != "captured"]
    out = {
        "version": "2.0", "date": "2026-12-31", "producer": "phase2c_verification/input_coverage_v2.py",
        "caveat": CAVEAT,
        "counts": {
            "enumerated": len(enumerated),
            "attempted": sum(1 for e in enumerated if e["outcome"] != "not-attempted"),
            "captured": cnt(outcome="captured"),
            "attempted_not_captured": cnt(outcome="attempted-not-captured"),
            "not_attempted": cnt(outcome="not-attempted"),
        },
        "by_source": {s: {"enumerated": cnt(source=s), "captured": cnt(source=s, outcome="captured"),
                          "not_attempted": cnt(source=s, outcome="not-attempted")}
                      for s in ("FRED", "NCES", "Census ACS")},
        "census_missing": {"count": len(census_missing),
                           "years": sorted({e["year"] for e in census_missing}),
                           "tables": sorted({e["table"] for e in census_missing}),
                           "note": "v1 sampled 2023 only and did not list these in the blocked-build inventory"},
        "build_blocked": blocked,
        "collections": base["collectons"], "external": base["external"],
        "caches": base["caches"], "config": base["config"],
        "urls": enumerated,
    }
    json.dump(out, open(os.path.join(HERE, "input_coverage_v2.json"), "w"), indent=1)
    print(json.dumps(out["counts"], indent=1))
    print(json.dumps(out["census_missing"]["count"]), [b["builder"] for b in blocked])
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""M leg — the state's own cost of the base. Federal net interest as % of GDP.

Why this sits beside the price index and not in it: the M panel shows what the
base costs a household (Brent, gasoline, diesel). This shows what the base costs
the state that carries it — the one fiscal line that is a schedule rather than a
vote, and the only series in the block that has genuinely doubled in a decade.

Sources are FRED, public domain:
  FYOINT   federal net interest outlays, fiscal year, millions of dollars
  GDP      nominal gross domestic product, quarterly, billions

Rules printed with the numbers, same as the M price panel:
  - the raw series are cached in the repo (debt_service_cache.json) so an offline
    build dates what it has instead of inventing a print;
  - every reading carries its own observation period, never the build date;
  - no dial, no composite, no leg score is derived here. The panel states that.
"""
import json, os, csv, sys, datetime, urllib.request

CACHE = "debt_service_cache.json"
OUT = "debt_service.json"
SERIES = {"net_interest": "FYOINT", "gdp": "GDP"}

def fetch():
    out = {"generated": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%MZ"), "series": {}}
    for key, sid in SERIES.items():
        url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=%s" % sid
        raw = urllib.request.urlopen(url, timeout=45).read().decode()
        rows = []
        for r in csv.DictReader(raw.splitlines()):
            d, v = list(r.items())[0][1], list(r.items())[1][1]
            if v in ("", "."):
                continue
            try:
                rows.append([d, float(v)])
            except ValueError:
                continue
        out["series"][key] = {"id": sid, "rows": len(rows), "data": rows}
    json.dump(out, open(CACHE, "w"))
    return out

def load():
    if "--fetch" in sys.argv or not os.path.exists(CACHE):
        return fetch()
    return json.load(open(CACHE))

c = load()
gdp = {d[:4]: v for d, v in c["series"]["gdp"]["data"] if d[5:7] == "07"}
pts = {}
for d, v in c["series"]["net_interest"]["data"]:
    y = d[:4]
    if y in gdp and gdp[y]:
        pts[int(y)] = round(v / 1000.0 / gdp[y] * 100, 3)
years = sorted(pts)
hist = [{"y": y, "pct": pts[y]} for y in years]
last = years[-1]
prior = [y for y in years if y <= last - 10][-1]
mx = max(hist, key=lambda r: r["pct"])
rank = sorted(pts.values()).index(pts[last]) + 1
doc = {
    "generated": datetime.date.today().isoformat(),
    "leg": "M",
    "label": "the state's own cost of the base",
    "status": "descriptive",
    "source": {"series": {k: c["series"][k]["id"] for k in SERIES},
               "provider": "FRED, Federal Reserve Bank of St. Louis (public domain)",
               "cache_fetched": c.get("generated")},
    "latest": {"year": last, "pct": pts[last]},
    "decade_ago": {"year": prior, "pct": pts[prior]},
    "change_pt": round(pts[last] - pts[prior], 2),
    "change_pct": round((pts[last] / pts[prior] - 1) * 100, 1),
    "series_max": {"year": mx["y"], "pct": mx["pct"]},
    "rank_of": {"rank": rank, "of": len(years)},
    "history": hist[-60:],
    "note": "Net interest outlays over nominal GDP, fiscal year. No dial, no composite, "
            "no leg score: this panel does not move M, and M does not read it.",
}
json.dump(doc, open(OUT, "w"), indent=1)
print("debt_service: %d-%d, latest %d = %.2f%% of GDP (rank %d of %d, 10y ago %.2f%%)"
      % (years[0], years[-1], last, pts[last], rank, len(years), pts[prior]))

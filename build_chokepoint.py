#!/usr/bin/env python3
"""Chokepoint throughput gauge. Source: IMF PortWatch daily chokepoint crossings
(free, ~5-day print lag), collected by /rool-drive/tools/chokepoint-collector.py.

Reads the collector CSV, emits chokepoint.json. Nothing here is typed in by hand:
baseline, latest print, streaks and lag are all derived.
Gauge contract: tanker crossings are the headline (the oil constraint);
total crossings are secondary and kept only because the old leg used them.
"""
import csv, json, datetime as dt
from collections import defaultdict

CSV = "/rool-drive/data/chokepoints/portwatch_chokepoints.csv"
OUT = "chokepoint.json"
CHOKE = "Strait of Hormuz"
BASE_YEAR = 2025          # pre-crisis baseline year
KILL_THRESHOLD = 40.0     # tankers/day that would begin a release test (83% of baseline)
KILL_PRINTS = 14

rows = list(csv.DictReader(open(CSV)))
h = [r for r in rows if r["portname"] == CHOKE]
if not h:
    raise SystemExit("no Hormuz rows in %s" % CSV)

def f(x):
    try: return float(x)
    except Exception: return 0.0

daily = {}
for r in h:
    d = r["date"]
    a = daily.setdefault(d, {"t": 0.0, "n": 0.0, "cap_t": 0.0})
    a["t"] += f(r["n_tanker"]); a["n"] += f(r["n_total"]); a["cap_t"] += f(r["capacity_tanker"])

dates = sorted(daily)
monthly = defaultdict(list)
for d in dates:
    monthly[d[:7]].append(daily[d])
series = []
for m in sorted(monthly):
    v = monthly[m]
    series.append({"m": m, "t": round(sum(x["t"] for x in v) / len(v), 2),
                   "n": round(sum(x["n"] for x in v) / len(v), 2), "days": len(v)})

base = [s for s in series if s["m"].startswith(str(BASE_YEAR))]
baseline_t = round(sum(s["t"] for s in base) / len(base), 1)
baseline_n = round(sum(s["n"] for s in base) / len(base), 1)

last = series[-1]
last_date = dates[-1]
lag = (dt.date.today() - dt.date.fromisoformat(last_date)).days

# consecutive prints at or above the release threshold, counting back from latest print
streak = 0
for d in reversed(dates):
    if daily[d]["t"] >= KILL_THRESHOLD: streak += 1
    else: break

# global picture: all chokepoints, to test whether rerouting absorbed the volume
allm = defaultdict(lambda: {"t": 0.0, "n": 0.0, "days": set()})
for r in rows:
    k = r["date"][:7]
    allm[k]["n"] += f(r["n_total"]); allm[k]["t"] += f(r["n_tanker"]); allm[k]["days"].add(r["date"])
glob = [{"m": k, "n": round(v["n"] / max(1, len(v["days"])), 1),
         "t": round(v["t"] / max(1, len(v["days"])), 1)} for k, v in sorted(allm.items())]
gb = [g["n"] for g in glob if g["m"].startswith(str(BASE_YEAR))]
gt = [g["t"] for g in glob if g["m"].startswith(str(BASE_YEAR))]
gbase = round(sum(gb) / len(gb), 1); gtbase = round(sum(gt) / len(gt), 1)
gl = glob[-1]

out = {
  "generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
  "generator": "build_chokepoint.py",
  "source": "IMF PortWatch daily chokepoint crossings (free, no key), collected daily to /rool-drive/data/chokepoints/",
  "subject": CHOKE,
  "unit": "vessel crossings per day",
  "baseline": {"year": BASE_YEAR, "tanker": baseline_t, "total": baseline_n,
               "note": "pre-crisis baseline; the old leg used total crossings against 85/day, which mixed tankers with general cargo"},
  "latest": {"month": last["m"], "tanker": last["t"], "total": last["n"],
             "tanker_pct": round(100 * last["t"] / baseline_t, 1) if baseline_t else None,
             "total_pct": round(100 * last["n"] / baseline_n, 1) if baseline_n else None},
  "last_print": last_date, "print_lag_days": lag,
  "thresholds": {"release_tanker": KILL_THRESHOLD, "release_prints": KILL_PRINTS, "streak_now": streak},
  "series": series[-18:],
  "global": {"baseline_total": gbase, "latest_month": gl["m"], "latest_total": gl["n"],
             "pct": round(100 * gl["n"] / gbase, 1) if gbase else None,
             "baseline_tanker": gtbase, "latest_tanker": gl["t"],
             "tanker_pct": round(100 * gl["t"] / gtbase, 1) if gtbase else None,
             "scope": "all 28 PortWatch chokepoints, per-day mean across the month"},
  "caveat": "AIS visibility degrades under attack and under sanctions evasion: a low print is ambiguous between fewer ships and less reporting. Crossings also count a ballast transit the same as a laden one.",
  "releases": [],
}
prev = None
for s in series:
    if prev is not None and prev["t"] >= 40 and s["t"] < 40:
        out["releases"].append({"month": s["m"], "from": prev["t"], "to": s["t"]})
    prev = s
json.dump(out, open(OUT, "w"), indent=1)
print("wrote %s: %s tankers/day %s (%.1f%% of %s baseline), print %s (%dd lag), global %.1f%% of baseline"
      % (OUT, last["t"], last["m"], 100*last["t"]/baseline_t, baseline_t, last_date, lag, out["global"]["pct"]))

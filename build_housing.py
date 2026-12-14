#!/usr/bin/env python3
"""M leg — what the base costs a household, split by tenure.

Owner side and renter side, built from public series, never pooled into one
composite. The reason for the split is in the note, not in a chart: two thirds
of households own, most owners hold mortgages priced before 2022 and are
therefore insulated from the payment shock rather than exposed to it. A single
national "housing affordability" number averages those two populations and
describes neither.

Sources, all public:
  FRED (public domain)
    MSPUS        median sales price of houses sold, quarterly, $
    MEHOINUSA646N median household income, annual, $
    MORTGAGE30US  30-year fixed mortgage rate, weekly, %
    RRVRUSQ156N rental vacancy rate, quarterly, %
    QUSHAM770A   homeownership rate, quarterly, %
    CUSR0000SEHA CPI rent of primary residence, monthly
  Census ACS 1-year via data.census.gov (no key; needs a UA header)
    B25064  median gross rent paid by renters, $
    B25119  median household income by tenure (003 = renter)
    B25070  gross rent as a share of household income, distribution
    B25003  tenure counts
    B25071  median gross rent as a share of household income

Rules printed with the numbers, same as 2.4a and 2.4c:
  - every series is cached in the repo (housing_cache.json) so an offline build
    dates what it has instead of inventing a print;
  - every reading carries its own observation period, never the build date;
  - no dial, no composite, no leg score. The panel states that on its face.
"""
import json, os, csv, sys, datetime, urllib.request

CACHE = "housing_cache.json"
OUT = "housing.json"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}

FRED = {
    "med_price":   "MSPUS",
    "med_hh_income": "MEHOINUSA646N",
    "mortgage30":  "MORTGAGE30US",
    "rental_vacancy": "RRVRUSQ156N",
    "homeownership": "QUSHAM770A",
    "cpi_rent":    "CUSR0000SEHA",
}
ACS_YEARS = list(range(2010, 2025))
ACS_TABLES = ["B25064", "B25119", "B25070", "B25003", "B25071"]


def fetch_fred(sid):
    url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=%s" % sid
    raw = urllib.request.urlopen(url, timeout=60).read().decode()
    rows = []
    for r in csv.DictReader(raw.splitlines()):
        d, v = list(r.items())[0][1], list(r.items())[1][1]
        if v in ("", "."):
            continue
        try:
            rows.append([d, float(v)])
        except ValueError:
            continue
    return rows


def fetch_acs(year, table):
    url = "https://data.census.gov/api/access/data/table?g=010XX00US&id=ACSDT1Y%s.%s" % (year, table)
    d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60))["response"]["data"]
    return dict(zip(d[0], d[1]))


def fetch():
    out = {"generated": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%MZ"), "fred": {}, "acs": {}}
    for key, sid in FRED.items():
        out["fred"][key] = {"id": sid, "data": fetch_fred(sid)}
        print("  fred %-10s %-14s %d rows" % (key, sid, len(out["fred"][key]["data"])))
    for y in ACS_YEARS:
        got = {}
        for t in ACS_TABLES:
            try:
                got[t] = fetch_acs(y, t)
            except Exception as e:  # a year the 1-year survey did not publish
                print("  acs %d %s: %s" % (y, t, str(e)[:40]))
        if len(got) == len(ACS_TABLES):
            out["acs"][str(y)] = got
            print("  acs %d ok" % y)
        else:
            print("  acs %d SKIPPED (incomplete)" % y)
    json.dump(out, open(CACHE, "w"))
    return out


def load():
    if "--fetch" in sys.argv or not os.path.exists(CACHE):
        return fetch()
    return json.load(open(CACHE))


def pct_rank(vals, x):
    """How many values in the series sit below x. Ties count as below, so the
    rank is the share of history the current reading has cleared."""
    return sum(1 for v in vals if v < x), len(vals)


def annual_mean(rows, year, months=None):
    v = [x for d, x in rows if d[:4] == str(year) and (months is None or d[5:7] in months)]
    return sum(v) / len(v) if v else None


def mortgage_payment(price, rate_pct, down=0.20, years=30):
    """Annual principal+interest on a fixed-rate loan, same shape as a bank
    calculation. This is a payment, not a price: it is what arrives in a
    household budget."""

    loan = price * (1 - down)
    i = rate_pct / 100.0 / 12.0
    n = years * 12
    if i == 0:
        m = loan / n
    else:
        m = loan * i / (1 - (1 + i) ** -n)
    return m * 12


c = load()
F = c["fred"]
A = c["acs"]

# ---------------- owner side ----------------
price_y = {}
for y in sorted({d[:4] for d, _ in F["med_price"]["data"]}):
    m = annual_mean(F["med_price"]["data"], y)
    if m:
        price_y[int(y)] = m
inc_y = {int(d[:4]): v for d, v in F["med_hh_income"]["data"]}
rate_y = {int(y): annual_mean(F["mortgage30"]["data"], y) for y in range(1971, 2030)}
rate_y = {k: v for k, v in rate_y.items() if v}

owner_series = []
for y in sorted(set(price_y) & set(inc_y)):
    pi = price_y[y] / inc_y[y]
    r = rate_y.get(y)
    row = {"y": y, "price": round(price_y[y]), "income": round(inc_y[y]), "price_income": round(pi, 3)}
    if r:
        row["rate"] = round(r, 2)
        row["payment"] = round(mortgage_payment(price_y[y], r))
        row["payment_income"] = round(row["payment"] / inc_y[y] * 100, 2)
    else:
        row["rate"] = None
        row["payment"] = None
        row["payment_income"] = None
    row["partial"] = y >= datetime.date.today().year  # a year still being filled
    owner_series.append(row)

# the ranked series excludes the partial year: a year with three quarters in it
# is not comparable to a year with four
complete = [r for r in owner_series if not r["partial"]]
pi_vals = [r["price_income"] for r in complete]
pi_last = complete[-1]
pi_rank = pct_rank(pi_vals, pi_last["price_income"])
pi_max = max(complete, key=lambda r: r["price_income"])

pay_series = [r for r in complete if r["payment_income"] is not None]
pay_vals = [r["payment_income"] for r in pay_series]
pay_last = pay_series[-1]
pay_rank = pct_rank(pay_vals, pay_last["payment_income"])
pay_max = max(pay_series, key=lambda r: r["payment_income"])
pay_min = min(pay_series, key=lambda r: r["payment_income"])
pay_2019 = next((r for r in pay_series if r["y"] == 2019), None)
pay_2021 = next((r for r in pay_series if r["y"] == 2021), None)
pay_peakyr = pay_max["y"]

# ---------------- renter side ----------------
def num(r, k):
    v = r.get(k)
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


renter_series = []
for y in sorted(int(k) for k in A):
    acs = A[str(y)]
    rent = num(acs["B25064"], "B25064_001E")
    rinc = num(acs["B25119"], "B25119_003E")
    tenure = acs["B25003"]
    renters = num(tenure, "B25003_003E")
    owners = num(tenure, "B25003_002E")
    dist = acs["B25070"]
    tot = num(dist, "B25070_001E")
    burden30 = sum(num(dist, "B25070_%03dE" % i) or 0 for i in range(7, 12))
    burden50 = sum(num(dist, "B25070_%03dE" % i) or 0 for i in (10, 11))
    med_ratio = num(acs["B25071"], "B25071_001E")
    if not (rent and rinc and tot):
        continue
    renter_series.append({
        "y": y,
        "rent": round(rent),
        "income": round(rinc),
        "rent_income": round(rent * 12 / rinc * 100, 1),   # ratio of medians
        "median_ratio": med_ratio,                          # median of ratios, ACS
        "burdened_30": round(burden30 / tot * 100, 1),
        "severe_50": round(burden50 / tot * 100, 1),
        "renters": round(renters) if renters else None,
        "owners": round(owners) if owners else None,
    })

ri_vals = [r["rent_income"] for r in renter_series]
ri_last = renter_series[-1]
ri_rank = pct_rank(ri_vals, ri_last["rent_income"])
ri_first = renter_series[0]
b30_vals = [r["burdened_30"] for r in renter_series]
b50_vals = [r["severe_50"] for r in renter_series]

vacancy = [{"q": d, "v": v} for d, v in F["rental_vacancy"]["data"]]
homeown = [{"q": d, "v": v} for d, v in F["homeownership"]["data"]]

# rent CPI, year over year, latest month
cpi = [(d, v) for d, v in F["cpi_rent"]["data"]]
by_month = {d[:7]: v for d, v in cpi}
cpi_yoy = None
if cpi:
    ld, lv = cpi[-1]
    pd = "%d-%s" % (int(ld[:4]) - 1, ld[5:7])
    if pd in by_month:
        cpi_yoy = {"month": ld[:7], "yoy": round((lv / by_month[pd] - 1) * 100, 2)}

doc = {
    "generated": datetime.date.today().isoformat(),
    "leg": "M",
    "label": "what the base costs a household, by tenure",
    "status": "descriptive",
    "source": {
        "fred": {k: v["id"] for k, v in F.items()},
        "acs": "Census ACS 1-year, tables %s, United States" % ", ".join(ACS_TABLES),
        "cache_fetched": c.get("generated"),
    },
    "owner": {
        "price_income": {
            "latest": pi_last, "series": owner_series,
            "rank": {"rank": pi_rank[0], "of": pi_rank[1]},
            "series_max": {"year": pi_max["y"], "value": pi_max["price_income"]},
            "first_year": complete[0]["y"],
        },
        "payment_income": {
            "latest": pay_last, "series": pay_series,
            "rank": {"rank": pay_rank[0], "of": pay_rank[1]},
            "series_max": {"year": pay_max["y"], "value": pay_max["payment_income"]},
            "series_min": {"year": pay_min["y"], "value": pay_min["payment_income"]},
            "y2019": pay_2019, "y2021": pay_2021,
            "first_year": pay_series[0]["y"],
            "assumptions": "median sales price of houses sold; 20% down; 30-year fixed at the year's average rate; principal and interest only, no tax or insurance",
        },
    },
    "renter": {
        "rent_income": {
            "latest": ri_last, "series": renter_series,
            "rank": {"rank": ri_rank[0], "of": ri_rank[1]},
            "first_year": ri_first["y"],
            "first": ri_first,
        },
        "burden": {
            "latest_30": ri_last["burdened_30"],
            "latest_50": ri_last["severe_50"],
            "series": [{"y": r["y"], "b30": r["burdened_30"], "b50": r["severe_50"]} for r in renter_series],
            "median_ratio": ri_last["median_ratio"],
        },
        "vacancy": {"latest": vacancy[-1] if vacancy else None, "series": vacancy},
        "cpi_rent_yoy": cpi_yoy,
        "tenure": {"owners": ri_last["owners"], "renters": ri_last["renters"],
                   "owner_share": round(ri_last["owners"] / (ri_last["owners"] + ri_last["renters"]) * 100, 1)},
    },
    "note": "Two populations, two panels. The owner series is a stock (median price over "
            "median income) plus a flow of burden (the monthly payment that stock "
            "implies). The renter series is a stock (median gross rent over median renter "
            "income) plus the Census distribution of rent-to-income. No composite is built "
            "across the two, no dial, and no leg score: this panel does not move M, and M "
            "does not read it. The composite test that retired the 2.4c dial applies here "
            "too and was not rerun to rescue this one.",
    "limits": [
        "Owners: the published series are national medians. Two thirds of households own, "
        "and most owners hold fixed-rate mortgages priced before 2022, so a high payment "
        "on a new loan is the cost of entering, not the cost of the base for those already "
        "in it.",
        "Renters: the ACS 1-year is an annual average and lags by about a year; 2020 has no "
        "standard 1-year release and the series skips it rather than interpolating.",
        "Neither side is a metro distribution. The national median describes no housing "
        "market that anyone actually lives in; the bottom decile of the distribution is "
        "where the burden binds and is not on this panel.",
        "No supply series: nothing here says whether the price is a shortage or a "
        "valuation, and the two have different political consequences.",
    ],
    "falsifier": "If payment_income sits at or above the 80th percentile of its own history "
                 "for two consecutive complete years while the E and G panels do not move, "
                 "the claim that housing cost transmits into regime pressure for this corpus "
                 "is wrong, and the panel stays descriptive permanently.",
    "kill_condition": "Retire the owner ratio if numerator and denominator stop covering "
                      "the same population (a BLS income coverage break, or a sales-price "
                      "revision that moves the 2022 peak by more than 0.2); retire the renter "
                      "ratio if ACS changes the B25064 or B25119 definition.",
}

json.dump(doc, open(OUT, "w"), indent=1)
print("housing: owner P/I %.2f (%d) rank %d/%d | payment/income %.1f%% rank %d/%d (peak %d %.1f%%)"
      % (pi_last["price_income"], pi_last["y"], pi_rank[0], pi_rank[1],
         pay_last["payment_income"], pay_rank[0], pay_rank[1],
         pay_max["y"], pay_max["payment_income"]))
print("housing: renter rent/income %.1f%% (%d) rank %d/%d | burden30 %.1f%% severe %.1f%% | vacancy %.1f%%"
      % (ri_last["rent_income"], ri_last["y"], ri_rank[0], ri_rank[1],
         ri_last["burdened_30"], ri_last["severe_50"], vacancy[-1]["v"]))

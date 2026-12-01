#!/usr/bin/env python3
"""build_leg2.py - the Leg 2 (elite overproduction) numerator layer.

WHY THIS EXISTS (2026-12-01). Leg 2 has been 'unpopulated' for four weeks because
it was specified as one instrument doing two jobs: a historical ratio that carries
the falsifier, and a live reading of the queue. Neither could be built, so the leg
was 'thin' in every summary.

This build does the half that can be done honestly: it puts the NUMERATOR series on
the board, from the primary source, computed at build time, so no figure is typed.
The denominator (statutory openings) and the absorption term are printed as unbuilt,
by name, with the reason. Under the v2 spec the leg reports 'unpopulated' until two
channels are complete - so this build does NOT claim a reading. It claims a series.
"""
import json, re, os, urllib.request, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "Mozilla/5.0 (CASS build; leg2 numerator)"}
OUT = os.path.join(HERE, "leg2_panel.json")

SOURCES = {
    "318.10": ("https://nces.ed.gov/programs/digest/d23/tables/dt23_318.10.asp",
               os.path.join("leg2_cache", "nces_318_10.html"),
               "NCES Digest 2023, Table 318.10"),
    "324.10": ("https://nces.ed.gov/programs/digest/d23/tables/dt23_324.10.asp",
               os.path.join("leg2_cache", "nces_324_10.html"),
               "NCES Digest 2023, Table 324.10"),
}


def _valid(body):
    if isinstance(body, bytes):
        body = body.decode("latin-1", "replace")
    """A response is only a table if it looks like one. On 2026-12-01 NCES began
    answering repeated requests with a 531-byte 'Currently Experiencing High Load'
    interstitial and an HTTP 200. The old fetch() wrote that straight over the good
    cache, so the next build parsed an error page. Never overwrite a cache with a
    body that is not a table."""
    if len(body) < 20000:
        return False
    low = body.lower()
    if "high load" in low:
        return False
    return "<tr" in low


def fetch(key):
    url, cache, label = SOURCES[key]
    path = os.path.join(HERE, cache) if not os.path.isabs(cache) else cache
    if os.path.exists(path):
        body = open(path, "rb").read()
        if not _valid(body):
            os.rename(path, path + ".rejected")
            body = b""
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=45) as r:
            body = r.read()
        if not _valid(body):
            raise ValueError("response is not a table (%d bytes)" % len(body))
        open(path, "wb").write(body)
        return body.decode("latin-1"), "fetched", label
    except Exception as e:
        if os.path.exists(path):
            return open(path, encoding="latin-1").read(), "cache (fetch failed: %s)" % type(e).__name__, label
        raise SystemExit("FATAL leg2: cannot fetch or read %s - %s" % (url, e))


def cells(row_html):
    return [re.sub("<[^>]+>", "", x).replace("\xa0", " ").strip()
            for x in re.findall(r"<t[dh].*?</t[dh]>", row_html, re.S)]


def num(x):
    x = (x or "").replace(",", "").strip()
    return int(x) if x.isdigit() else None


def year_end(label):
    m = re.match(r"(\d{4})-(\d{2})", label)
    return int(m.group(1)[:2] + m.group(2))


def loglinear(points):
    import math
    xs = [p["year"] for p in points]
    ys = [math.log(p["n"]) for p in points]
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    a = my - b * mx
    res = [y - (a + b * x) for x, y in zip(xs, ys)]
    ss_res = sum(r * r for r in res)
    ss_tot = sum((y - my) ** 2 for y in ys)
    sd = (ss_res / (n - 2)) ** 0.5
    latest = res[-1] / sd if sd else 0.0
    return {"slope_per_year": round(b, 6),
            "pct_per_decade": round((math.exp(b * 10) - 1) * 100, 2),
            "r2": round(1 - ss_res / ss_tot, 4),
            "resid_sd_log": round(sd, 4),
            "latest_resid_sd": round(latest, 2)}


def main():
    html_318, how_318, lab_318 = fetch("318.10")
    html_324, how_324, lab_324 = fetch("324.10")

    rows = re.findall(r"<tr.*?</tr>", html_318, re.S)
    masters, docs = [], []
    for r in rows:
        c = cells(r)
        if len(c) >= 17 and re.fullmatch(r"\d{4}-\d{2}", c[0]):
            y = year_end(c[0])
            m, d = num(c[12]), num(c[16])
            if m and y >= 1948:
                masters.append({"year": y, "label": c[0], "n": m})
            if d and y >= 1948:
                docs.append({"year": y, "label": c[0], "n": d})

    rows = re.findall(r"<tr.*?</tr>", html_324, re.S)
    # Do not index a fixed row for the header: NCES markup gains and loses spacer
    # rows between fetches, and a hard rows[3] turned a cosmetic change into a build
    # failure. Find the first row that actually carries two or more year labels.
    hdr = None
    for r in rows[:12]:
        c = cells(r)
        if sum(1 for h in c if re.fullmatch(r"\d{4}-\d{2}", h)) >= 2:
            hdr = c
            break
    year_cols = []
    for i, h in enumerate(hdr or []):
        if re.fullmatch(r"\d{4}-\d{2}", h):
            year_cols.append((i, year_end(h), h))
    law = []
    for r in rows:
        c = cells(r)
        if c and re.match(r"^legal professions", c[0], re.I):
            for i, y, lab in year_cols:
                v = num(c[i]) if i < len(c) else None
                if v:
                    law.append({"year": y, "label": lab, "n": v})
            break
    law_how = "fetched/cache"
    if not law:
        # Labelled fallback, not a silent substitution: the extracted series is
        # committed beside the build with its own provenance record.
        fb = os.path.join(HERE, "leg2_law_series.json")
        if not os.path.exists(fb):
            raise SystemExit("FATAL leg2: 'Legal professions and studies' row not found in 324.10 and no fallback series")
        law = json.load(open(fb))["series"]
        law_how = "fallback (committed extraction)"
        how_324 = how_324 + "; parsed row unavailable, series carried from leg2_law_series.json"

    def channel(name, label, pts, note):
        peak = max(pts, key=lambda p: p["n"])
        latest = pts[-1]
        return {"name": name, "label": label,
                "unit": "degrees conferred, US total, academic year",
                "n_points": len(pts), "first": pts[0], "latest": latest, "peak": peak,
                "off_peak_pct": round((latest["n"] / peak["n"] - 1) * 100, 1),
                "trend": loglinear(pts), "note": note, "series": pts}

    chans = [
        channel("Law", "J.D. - first-professional, legal professions and studies", law,
                "Header years only before 2012-13; the fit uses the points that exist."),
        channel("Academe", "Doctor's degrees (Ph.D., Ed.D. and comparable)", docs,
                "Annual since 1948 in the fit window."),
        channel("Professional", "Master's degrees (widest channel, weakest read)", masters,
                "Annual since 1948. This channel has no cohort-matched absorption series at all."),
    ]

    payload = {
        "as_of": datetime.date.today().isoformat(),
        "generated_by": "build_leg2.py",
        "leg": "leg_2_elite_overproduction",
        "leg_status": "unpopulated",
        "leg_status_why": ("The v2 spec requires two complete channels (numerator, statutory denominator "
                           "and absorption) before the leg reads at all. No channel has a denominator or "
                           "an absorption term built, so the leg reports unpopulated rather than reporting "
                           "the one column that exists."),
        "sources": [
            {"table": lab_318, "url": SOURCES["318.10"][0], "state": how_318,
             "used_for": "master's and doctor's totals, annual"},
            {"table": lab_324, "url": SOURCES["324.10"][0], "state": how_324,
             "used_for": "J.D. / first-professional legal degrees, header years"},
        ],
        "channels": chans,
        "missing_terms": [
            {"term": "denominator - statutory openings", "status": "unbuilt",
             "what_it_needs": ("Authorised Article III judgeships by statute and date (FJC), net new "
                               "tenure-line faculty (IPEDS), net new professional/managerial positions "
                               "(BLS CES). The FJC chronology is served by script, not a table, so it "
                               "needs a parser rather than a fetch."),
             "why_it_matters": ("Without a denominator a growing numerator cannot be distinguished from a "
                                "growing profession. That distinction is the leg.")},
            {"term": "absorption - entrants into the target occupation", "status": "unbuilt",
             "what_it_needs": ("NALP employment for law (annual since 1974), SED postgraduation commitments "
                               "for academe. No pre-1974 five-year cohort match exists."),
             "why_it_matters": ("A credential surge that is absorbed is expansion, not overproduction. "
                                "Absorption is the mechanism term, not a caveat.")},
            {"term": "outlet latency - time-to-seat (leg 2c)", "status": "unbuilt",
             "what_it_needs": ("A personnel_event collection: vacancy date, nomination date, seating date, "
                               "per statutory seat. Nothing on disk yet."),
             "why_it_matters": ("It is the half that can be built from the corpus alone, in days rather than "
                                "decades, and it is the half that would give a live reading.")},
        ],
        "refusals": [
            {"question": "Is this a pressure reading?", "answer": "No",
             "why": ("A numerator trend with no denominator and no absorption is a civilisation trajectory. "
                     "Level always rises, so it fires everywhere - which is exactly how the A-team leg failed "
                     "(72% of cases, 9 of 14 non-ruptures).")},
            {"question": "Does it feed M, G, E or T?", "answer": "No",
             "why": "No exchange rate exists from degrees conferred to a 0-100 load. Nothing reads this panel."},
            {"question": "Does it score a band or a stage?", "answer": "No",
             "why": "The bands in the v2 spec apply to a ratio with absorption. There is no ratio here."},
        ],
        "targets": {
            "peak_year_law": chans[0]["peak"]["label"],
            "note": ("Recorded so a later build can be checked against the same source: the law numerator "
                     "peaked in 2012-13 and has fallen since - a fact about the profession, not yet a fact "
                     "about the leg."),
        },
    }
    json.dump(payload, open(OUT, "w"), indent=1)
    print("leg2_panel.json: %d numerator channels, leg_status=%s, law n=%d, docs n=%d, masters n=%d" % (
        len(chans), payload["leg_status"], chans[0]["n_points"], chans[1]["n_points"], chans[2]["n_points"]))


if __name__ == "__main__":
    main()

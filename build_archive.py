#!/usr/bin/env python3
# Daily Read archive builder — converts Daily Read*.md into archive/<slug>.html
# pages styled like the dashboard, and regenerates archive/index.json (the
# client-side search index). Called by sync_data.sh so the archive grows
# automatically with every push. 2026-10-14, owner-approved feature.
import json, glob, os, re, html as H, subprocess, sys, datetime

REPO = os.path.dirname(os.path.abspath(__file__))
ARCH = os.path.join(REPO, "archive")
os.makedirs(ARCH, exist_ok=True)

TEMPLATE = """<!doctype html><html lang=en><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>{title} — CASS Daily Read Archive</title>
<link rel=stylesheet href="../style.css">
<body><div class=z4><div class=z21><a class=znav href="../archive.html">← Archive</a>
<span class=z0>{edate}</span></div>
<h1>Daily Read <span class=z18>— {pretty}</span></h1>
<p class=z11>{filed}</p></div>
<article class=z37 style="padding:18px 20px">
{body}
</article>
<p class=z13 style="text-align:center;margin:18px 0">CASS Intelligence Board · <a href="../archive.html">back to archive</a> · <a href="../Internal%20Telemetry.html">live board</a></p>
</body></html>"""


MONTHS={"January":1,"February":2,"March":3,"April":4,"May":5,"June":6,"July":7,
        "August":8,"September":9,"October":10,"November":11,"December":12}
def date_from_content(content):
    m=re.search(r"DATE:\s*(\d{4}-\d{2}-\d{2})",content)
    if m: return m.group(1)
    m=re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s+(\d{4})",content)
    if m: return f"{m.group(3)}-{MONTHS[m.group(1)]:02d}-{int(m.group(2)):02d}"
    return None

def slugify(name, content=""):
    stem = re.sub(r"\.md$", "", name)
    m = re.search(r"(\d{4}-\d{2}-\d{2})", stem)
    if not m:  # undated source file (Daily Read.md) — take DATE: from content
        m = re.search(r"DATE:\s*(\d{4}-\d{2}-\d{2})", content)
    base = m.group(1) if m else stem
    tag = "evening" if "evening" in stem.lower() else "morning"
    return f"daily-read-{base}-{tag}"

def to_html(md_path):
    out = subprocess.run(["pandoc", "-f", "markdown", "-t", "html", md_path],
                         capture_output=True, text=True, check=True)
    return out.stdout

def plain_text(html_body):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html_body, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", H.unescape(t)).strip()

entries = []
# 2026-12-04 FIX: the day-roll MOVES a finished edition from the repo root into
# archive/, so a root-only glob stopped seeing every past edition and the index
# rebuild silently dropped them -- 51 pages existed on disk, 15 were searchable.
# Scan both locations, de-duplicate by slug, and keep the fullest source.
_cands = sorted(glob.glob(os.path.join(REPO, "Daily Read*.md"))
                + glob.glob(os.path.join(ARCH, "Daily Read*.md")))
_seen = {}
for _p in _cands:
    try:
        _c = open(_p, encoding="utf-8").read()
    except OSError:
        continue
    _s = slugify(os.path.basename(_p), _c)
    if _s not in _seen or len(_c) > len(_seen[_s][1]):
        _seen[_s] = (_p, _c)
for md in sorted(_p for _p, _ in _seen.values()):
    _raw = open(md, encoding="utf-8").read() if os.path.getsize(md) else ""
    # Skip empty/reset rolling file with no parseable date anywhere (content or
    # filename) — prevents the 2026-10-22 'Daily Read-morning' garbage-entry bug.
    # Dated prose editions with no DATE: line still archive via filename date.
    if not _raw.strip() or (date_from_content(_raw) is None
                            and not re.search(r"\d{4}-\d{2}-\d{2}", os.path.basename(md))):
        print(f"skipped (no date or empty): {os.path.basename(md)}")
        continue
    name = os.path.basename(md)
    raw = open(md).read()
    slug = slugify(name, raw) if re.search(r"\d{4}-\d{2}-\d{2}", name) else slugify(date_from_content(raw) or name, raw)
    body = to_html(md)
    txt = plain_text(body)
    # 2026-11-22 FIX: a day-roll reset template parses fine (it has DATE:) but has
    # no edition in it. It was being written to archive/ as a real page the moment
    # the roll reset the file, so the archive grew a blank 11-22 edition and the
    # index advertised it. An edition with no cards is not an edition -- skip it
    # and leave it out of the index until a wire run fills it.
    if ("no sections filed yet" in txt and len(_raw) < 600
            and not re.search(r"^\[\d{2}:\d{2}\]", _raw, re.M)):
        print(f"skipped (reset template, no cards filed): {os.path.basename(md)}")
        continue
    m = re.search(r"DATE:\s*(\S+)", txt)
    # 2026-12-04 FIX: three archived editions carried a stale DATE: line from the
    # previous day (the rolling file was copied forward), so the page was filed
    # under the wrong day. The filename date is what the day-roll wrote it as.
    _nm = re.search(r"(\d{4}-\d{2}-\d{2})", name)
    edate = _nm.group(1) if _nm else (date_from_content(raw) or slug)
    h1 = next((l for l in open(md).read().splitlines() if l.startswith("# ")), name)
    pretty = re.sub(r"^# |^The (Morning|Evening) Read — ", "", h1).strip()
    if not pretty or pretty == "The Daily Read":
        # bare header — synthesize a dated title from the edition date
        d = date_from_content(raw) or slug
        if not d or not re.match(r"\d{4}-\d{2}-\d{2}", d):
            d = "undated"
        y, mo, dy = (d.split("+") + ["", ""])[0].split("-") if re.match(r"\d{4}-\d{2}-\d{2}", d) else ("", "", "")
        month = {v: k for k, v in MONTHS.items()}.get(int(mo) if mo else 0, "")
        edition = "Evening" if "evening" in (raw[:400].lower() + h1.lower() + name.lower()) else "Morning"
        weekday = datetime.date(int(y), int(mo), int(dy)).strftime("%A") if y else ""
        pretty = f"The {edition} Read — {weekday}, {month} {int(dy)}, {y}".replace(" , ", " ")
    fm = re.search(r"Filed ~(\d{2}:\d{2} ET)", txt)
    filed = f"Filed ~{fm.group(1)}" if fm else ""
    html_doc = TEMPLATE.format(title=H.escape(pretty), edate=edate, pretty=H.escape(pretty),
                               filed=filed, body=body, file=H.escape(name))
    out_path = os.path.join(ARCH, slug + ".html")
    open(out_path, "w").write(html_doc)
    # summary: first SUMMARY block bullets (search hits show these too)
    sm = re.search(r"SUMMARY:\s*\n(.*?)(?:\nWATCHING:|\n)", txt)
    summary = sm.group(1).strip() if sm else ""
    entries.append({"date": edate, "title": pretty, "file": f"archive/{slug}.html",
                    "slug": slug, "filed": filed, "summary": summary, "text": txt})
    print(f"archived: {name} -> archive/{slug}.html ({len(txt)} chars)")

# Carry forward any archived page whose Markdown source is gone, by reading the
# page back. Without this the rebuild erases real editions from search entirely.
_have = {os.path.basename(e["file"])[:-5] for e in entries}
for hp in sorted(glob.glob(os.path.join(ARCH, "daily-read-*.html"))):
    s = os.path.basename(hp)[:-5]
    if s in _have:
        continue
    doc = open(hp, encoding="utf-8").read()
    tm = re.search(r"<h1>(.*?)</h1>", doc, re.S)
    title = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", tm.group(1))).strip() if tm else s
    dm = re.search(r"<span class=z0>(.*?)</span>", doc, re.S)
    edate = H.unescape(dm.group(1)).strip() if dm else (re.search(r"\d{4}-\d{2}-\d{2}", s).group(0) if re.search(r"\d{4}-\d{2}-\d{2}", s) else "undated")
    fm2 = re.search(r"<p class=z11>(.*?)</p>", doc, re.S)
    filed = H.unescape(re.sub(r"<[^>]+>", " ", fm2.group(1))).strip() if fm2 else ""
    am = re.search(r"<article[^>]*>(.*?)</article>", doc, re.S)
    txt = plain_text(am.group(1)) if am else ""
    # A placeholder page (day-roll reset, no wire run) is not an edition.
    if len(txt) < 600 and "no sections filed yet" in txt:
        print(f"skipped placeholder page: archive/{s}.html")
        continue
    entries.append({"date": edate, "title": H.unescape(title), "file": f"archive/{s}.html",
                    "slug": s, "filed": filed, "summary": "", "text": txt})
    print(f"carried forward (no .md source): archive/{s}.html ({len(txt)} chars)")

# 2026-12-04: an edition whose prose carried no DATE: line was indexed with its
# slug as the date, which sorted it to the top and printed a filename in the
# archive header. Recover the date from the slug, then the title.
for _e in entries:
    if not re.match(r"^\d{4}-\d{2}-\d{2}", _e["date"] or ""):
        _m = (re.search(r"\d{4}-\d{2}-\d{2}", _e.get("slug", ""))
              or re.search(r"\d{4}-\d{2}-\d{2}", _e.get("title", "")))
        if _m:
            _e["date"] = _m.group(0)

entries.sort(key=lambda e: e["date"], reverse=True)
idx = [{k: e[k] for k in ("date", "title", "file", "filed", "summary")} | {"text": e["text"]} for e in entries]
json.dump(idx, open(os.path.join(ARCH, "index.json"), "w"), indent=1)
print(f"index: {len(idx)} editions -> archive/index.json")

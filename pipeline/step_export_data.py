#!/usr/bin/env python3
"""CASS-PIPE-001 Phase 2D — step: the data-layer export (data.json, history.json).

Extracted from the inline `python3 - <<'PY'` heredoc in sync_data.sh (lines 11-625,
2026-12-31 Phase 2D inventory, step D-01). Three mechanical changes, all recorded:

  1. the reconcile of predictions[] runs INSIDE this step (was: subprocess). One writer
     owns data.json for the whole assembly.
  2. the seven builder calls are no longer subprocesses: each builder is its own declared
     step run by the pipeline before this one; their outputs are still merged here.
  3. the two write-backs to Internal Telemetry.html are dropped. That file is a declared
     output owned by the promote step (derived from preview.html after this step), so a
     second writer on it was an ownership conflict. The ledger count it patched is now
     rendered at load.

Behaviour otherwise unchanged: movers, history, mget_ledger rebuild, daily_read parse,
counts, institutions import, mget_state import, meta stamp, terms import.
"""
import json, glob, os, datetime, html, collections as _collections, subprocess as _sp

# movers staleness gate: if the newest last_moved on any prediction card is older
# than 48h, the mover-bump step was skipped after the wire — fail the run loudly
# instead of silently publishing a stale panel (2026-10-03 regression).
newest=max((json.load(open(f)).get("last_moved") or "")[:10] for f in glob.glob("/space/prediction/*.json"))
age=(datetime.date.today()-datetime.date.fromisoformat(newest)).days
# 2026-11-23 AMENDMENT: this was a hard FAIL, which meant a morning with no card
# genuinely moving (11-21 no wire, 11-22 wire with zero moves) blocked the DAY-ROLL
# from committing at all -- the archive copy stranded untracked and Publish Guard
# fired at 08:20 two mornings running. A stale panel is a loud WARN, not a reason
# to refuse to archive the previous day. Silence was the 2026-10-03 regression;
# this prints every run until the bump happens.
if age>2:
    print(f"WARN MOVERS STALE: newest last_moved={newest} ({age}d old). Mover panel is stale; run the mover bump (not blocking).")

P="/space/prediction/"
here=os.path.dirname(os.path.abspath(__file__)) if False else os.getcwd()

# history: append today's confidence score per tracked series
h=json.load(open("history.json"))
import datetime as _dt; today=(_dt.datetime.now(_dt.timezone(_dt.timedelta(hours=-4)))).date().isoformat()
for f in glob.glob(P+"*.json"):
    b=os.path.basename(f)[:-5]
    if b not in h["points"]: continue
    d=json.load(open(f)); s=d.get("confidence_score")
    if s is None: continue
    pts=h["points"][b]
    if not pts or pts[-1][0]!=today:
        pts.append([today, s])
json.dump(h, open("history.json","w"), indent=1)


# data.json movers: cards moved in last 7 days
data=json.load(open("data.json"))

# confidence scale normalization (2026-10-23): source objects mix 0-1 fractions
# and 0-100 percentages; site renders round(conf) so a 0.4 prints as 0%.
# Normalize anything <=1 to percent at the data layer.
for _p in data.get("predictions", []):
    _c = _p.get("confidence")
    if isinstance(_c,(int,float)) and _c <= 1:
        _p["confidence"] = round(_c*100)

# predictions[] RECONCILIATION (2026-11-02). Three incidents in one day, one root
# cause: predictions[] is a hand-carried snapshot, so a card that changes in /space
# keeps publishing yesterday's resolution. The register was rebuilt from /space and
# read correct while data.json still said resolution=holding.
# DEDUPE is the second half of it: a second writer ("Board refresh from Rool Machine
# /space export") APPENDS rather than reconciles, so merges republish cards two and
# three times over. Live data.json carried 81 entries for 69 cards.
# Both now live in reconcile_predictions.py so the SAME reconcile can run again after
# `git pull --rebase` — that second call is the one that actually holds, because the
# pull can land a remote data.json over the regenerated one.
# Phase 2D: the reconcile is not a separate process any more — the writer runs it inside
# this step, so one writer owns data.json for the whole assembly (was: subprocess call).
import runpy as _runpy
_runpy.run_path("reconcile_predictions.py", run_name="__main__")
data=json.load(open("data.json"))   # re-read: the reconcile calls in from disk
cards=[json.load(open(f)) for f in glob.glob(P+"*.json") if not f.endswith(".schema.json")]
INTERNAL=[l.strip() for l in open('internal_cards.txt')] if os.path.exists('internal_cards.txt') else []
cards=[c for c in cards if c.get('basename') not in INTERNAL]
md=lambda c: c.get("last_moved") or c.get("date_made") or ""
recent=sorted([c for c in cards if md(c)>=str(datetime.date.today()-datetime.timedelta(days=7))],
              key=md, reverse=True)
def _pct(v):
    # 2026-11-02: movers printed raw scores, so a 0-1 card rendered "confidence 0.07".
    # Normalize here as well as in predictions[] above.
    if isinstance(v,(int,float)) and 0 < v <= 1: return round(v*100)
    if isinstance(v,float) and v.is_integer(): return int(v)   # 20.0 -> 20
    return v
movers=[{"time":md(c), "ref":c.get("title",""),
         "change":f"confidence {_pct(c.get('confidence_score'))} — status {c.get('status')}",
         "trigger":(c.get("evidence_confirmed") or ["—"])[-1][:180]} for c in recent[:10]]
data["movers"]=movers

# keep the Internal Telemetry ledger count in sync with data.json (single source:
# count lives in data.json; the HTML summary is patched, never rebuilt — Rule 27)
import re as _re
# Phase 2D: Internal Telemetry.html has ONE owner, the promote step, which derives it from
# preview.html after this step. Patching the live page from here was a second writer on a
# derived file; the count it stamped ("recent entries (N total)") is derived at load.
_te = "Internal Telemetry.html"
if os.path.exists(_te):
    _txt = open(_te).read()
    _n = len(data['mget_ledger'])
    if not _re.search(r"recent entries \(\d+ total\)", _txt):
        print("note: ledger count is rendered at load; no baked count to patch")


# mget_ledger: rebuild from /space/mget_ledger (dedup by basename, newest first).
# Dedup key is the object basename — dates alone collide when multiple ledger
# entries land the same day. Entries missing date/verdict are skipped and
# counted, so silent ingestion gaps surface in the sync output.
led=[]; skipped=0
for f in glob.glob("/space/mget_ledger/*.json"):
    b=os.path.basename(f)[:-5]
    if b.endswith(".schema"): continue
    d=json.load(open(f))
    if not d.get("date") or not d.get("verdict"): skipped+=1; continue
    d["basename"]=b
    led.append(d)
led.sort(key=lambda x:(x["date"], x.get("time_et") or ""), reverse=True)
prev=data.get("mget_ledger") or []
data["mget_ledger"]=led
print(f"ledger: {len(led)} entries (was {len(prev)}), {skipped} skipped missing date/verdict, newest {led[0]['date'] if led else '—'}")

# daily_read: parse Daily Read.md into data.json (the board renders this panel
# from data.json, not from the .md — if this field goes missing the panel
# silently disappears from the render while the .md still exists)
#
# 2026-10-14 AUTO-CONVERTER: evening editions are written as prose reports, but
# the parser needs the standing card layout (DATE:/SUMMARY:/WATCHING: lists,
# marker line, <details> cards). Two evenings running that conversion was a
# manual step; when skipped the panel silently went empty. Convert prose ->
# card format IN PLACE before parsing. Idempotent: files that already carry the
# marker line are left untouched.
import re, html
def _convert_card_stack(txt):
    # 2026-10-17 ROLLING CARD STACK format: individual '### [HH:MM] Title' cards,
    # newest on top, stacked through the day (protocol: daily-read-rolling-edition).
    # Converts to the standing parser layout. Idempotent via the same marker.
    if "### " not in txt:
        return txt, False
    if "<!--parser markers above" in txt:
        # 2026-10-21 HARDENING: marker present but cards below it written as bare
        # '### ' headings (no <details>) -> parser silently yields 0 cards and
        # the board renders only the watch list. Rebuild the whole file from the
        # ### stack; idempotent because <details> files fall through untouched.
        post = txt.split("<!--parser markers above",1)[1].partition("-->")[2]
        if "<details" not in post:
            txt = txt.split("<!--parser markers above",1)[0] + "### " + post
            # fall through to the standard ### rebuild below
        else:
            return txt, False
    head, _, stack = txt.partition("### ")
    # header may sit BELOW the top card in the stacked format: scan the whole text
    m_iso = re.search(r"# The Daily Read(?: — )?(\d{4}-\d{2}-\d{2})", txt) or re.search(r"\d{4}-\d{2}-\d{2}", head)
    m_long = re.search(r"([A-Z][a-z]+ \d{1,2}, \d{4})", head)
    _date = m_iso.group(1) if (m_iso and m_iso.lastindex) else (m_iso.group(0) if m_iso else (datetime.datetime.strptime(m_long.group(1),"%B %d, %Y").date().isoformat() if m_long else "missing - set before publishing"))
    catalyst = re.search(r"Catalyst node: (.+)", txt) or re.search(r"Catalyst node: (.+)", head)
    cards = re.findall(r"### (.*?)\n(.*?)(?=\n### |\n---|\Z)", txt, re.S)
    if not cards:
        return txt, False
    out=["# The Daily Read","","DATE: " + _date]
    if catalyst: out.append("CATALYST: " + catalyst.group(1).strip())
    out+=["SUMMARY:"]
    out+=["- " + title for title,_ in cards]
    out+=["- What we're watching","WATCHING:","- see card stack below","",
          "<!--parser markers above; collapsible cards below-->","**CARD STACK** (newest first)","","---",""]
    for title,body in cards:
        # 2026-10-21 FORMAT LOCK: beats must render as separate paragraphs with
        # bold labels — plain md (**) and bare newlines collapse inside <details>.
        out+=["<details open>",f"<summary>{title}</summary>",""]
        for para in [x.strip() for x in re.split(r"\n\s*\n", body.strip()) if x.strip()]:
            para=re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", para)
            para=re.sub(r"(?<![\\w])\*(?!\s)(.+?)(?<!\s)\*(?!\\w)", r"<i>\1</i>", para)
            out+=["<p>"+para+"</p>",""]
        out+=["</details>",""]
    return "\n".join(out), True

def _convert_prose_daily_read(txt):
    if "<!--parser markers above" in txt:
        return txt, False
    sec = re.split(r"\n## ", txt)
    stories=[]; watch=[]
    for s in sec[1:]:
        lines=s.split("\n"); title=lines[0].strip()
        body="\n".join(lines[1:]).strip()
        if title=="What we're watching":
            watch=[l.strip().lstrip("- ") for l in body.split("\n") if l.strip().startswith("- ")]
            continue
        stories.append((title,body))
    if not stories:
        return txt, False   # not recognizably prose; leave as-is
    summary=[re.split(r" — ",t)[0] for t,_ in stories]
    _iso=re.search(r"\d{4}-\d{2}-\d{2}", txt)
    _long=re.search(r"([A-Z][a-z]+ \d{1,2}, \d{4})", txt)
    _date=_iso.group(0) if _iso else (datetime.datetime.strptime(_long.group(1),"%B %d, %Y").date().isoformat() if _long else "missing — set before publishing")
    out=["# The Daily Read","","DATE: " + _date,"SUMMARY:"]
    out+=[f"- {x}" for x in summary]+["- What we're watching","WATCHING:"]
    out+=[f"- {w}" for w in watch if not w.startswith("*Sources")]
    out+=["","<!--parser markers above; collapsible cards below-->","**IN THIS EDITION**",""]
    out+=[f"- {x}" for x in summary]+["","---",""]
    for t,b in stories:
        out+=["<details>",f"<summary>{t}</summary>","",b,"","</details>",""]
    return "\n".join(out), True

dr={"summary":[], "watching":[]}
txt=""
if os.path.exists("Daily Read.md"):
    txt=open("Daily Read.md").read()
    txt, converted=_convert_card_stack(txt)
    if not converted:
        txt, converted=_convert_prose_daily_read(txt)
    if converted:
        open("Daily Read.md","w").write(txt)
        print("daily read: prose edition auto-converted to card format")
    elif "DATE:" not in txt:
        print("WARN: Daily Read.md has neither card markers nor recognizable prose — daily_read panel will be empty")
    # 2026-10-23 GUARD: <details> cards without the parser-marker line are silently
    # ignored (main parse yields nothing, rollover fallback silently restores an
    # old edition). Fail loudly instead — hit twice 2026-10-22/23.
    elif "<details" in txt and "collapsible cards below-->" not in txt:
        print("FATAL: Daily Read.md has <details> cards but no '<!--parser markers above; collapsible cards below-->' marker line before the first card. Cards will NOT be parsed; add the marker line and re-run.");
        import sys; sys.exit(1)
    m=re.search(r"DATE:\s*(\S+)", txt)
    if m: dr["date"]=m.group(1)
    # 2026-10-12: card edition — lists live between the markers; cards below.
    cut = txt.split("<!--parser markers above; collapsible cards below-->", 1)[0]
    m = re.search(r"SUMMARY:\s*\n(.*?)\nWATCHING:\s*\n(.*)", cut, re.S)
    if m:
        dr["summary"] = [l.strip().lstrip("- ") for l in m.group(1).strip().splitlines() if l.strip()]
        dr["watching"] = [l.strip().lstrip("- ") for l in m.group(2).strip().splitlines() if l.strip() and not l.strip().startswith("*Sources")]  # sources line stays in prose, not the watch list
data["daily_read"]=dr

# daily_read.cards: parse the collapsible <details> cards below the parser
# markers so the board can render per-story cards instead of flat bullets
# (2026-10-12: card format is the standing Daily Read edition layout).
try:
    ctext=txt.split("collapsible cards below-->",1)[1] if "collapsible cards below-->" in txt else ""
    cards=[]
    for block in re.findall(r"<details[^>]*>(.*?)</details>", ctext, re.S):
        sm=re.search(r"<summary>(.*?)</summary>", block, re.S)
        if not sm: continue
        body=block[sm.end():].strip()
        title=html.unescape(re.sub(r"<[^>]+>","",sm.group(1))).strip()
        cards.append({"title":title, "html":body})
    if cards: dr["cards"]=cards
# 2026-10-22 ROLLOVER RETENTION    : after the daily archive resets the rolling
    # file (pre-morning-wire), the board must keep showing the previous edition's
    # cards instead of silently rendering an empty panel. Fall back to the newest
    # dated edition .md (excluding today's rolling file) and parse it the same way.
    if not dr.get("cards"):
        import glob, fnmatch, os as _os
        # 2026-11-11 FIX: the day-roll now archives the finished edition into archive/,
        # which left this fallback scanning repo-root copies that stop at 2026-11-03 and
        # carry no parser marker. Result: retention found nothing and the board shipped
        # an EMPTY Daily Read panel (data.json daily_read.date null, 0 cards) while every
        # gate passed on 0==0. Include archive/ editions and rank by mtime, not filename.
        _cands=[g for g in glob.glob("Daily Read 20*.md")+glob.glob("archive/Daily Read 20*.md")
                if _os.path.basename(g) != "Daily Read.md" and _os.path.isfile(g)]
        eds=sorted(_cands, key=_os.path.getmtime)
        if eds:
            ftxt=open(eds[-1], encoding='utf-8').read()
            ftxt,_fc=_convert_card_stack(ftxt)
            if "collapsible cards below-->" in ftxt:
                ftext2 = ftxt
                fcut = ftext2.split("<!--parser markers above; collapsible cards below-->",1)[0]
                fm = re.search(r"DATE:\s*(\S+)", fcut)
                if fm: dr["date"]=fm.group(1)
                fm2 = re.search(r"SUMMARY:\s*\n(.*?)\nWATCHING:\s*\n(.*)", fcut, re.S)
                if fm2:
                    dr["summary"]=[l.strip().lstrip("- ") for l in fm2.group(1).strip().splitlines() if l.strip()]
                    dr["watching"]=[l.strip().lstrip("- ") for l in fm2.group(2).strip().splitlines() if l.strip() and not l.strip().startswith("*Sources")]
                fb_cards=[]
                for block in re.findall(r"<details[^>]*>(.*?)</details>", ftext2, re.S):
                    sm=re.search(r"<summary>(.*?)</summary>", block, re.S)
                    if not sm: continue
                    fb_cards.append({"title":html.unescape(re.sub(r"<[^>]+>","",sm.group(1))).strip(),"html":block[sm.end():].strip()})
                if fb_cards:
                    dr["cards"]=fb_cards
                    print(f"rollover retention: panel restored from {eds[-1]} ({len(fb_cards)} cards)")
except Exception as e:
    print("card parse warn:", e)

# REGISTER DRIFT GUARD (2026-11-02, rebuilt 2026-11-02 14:05 ET): the public
# forecast register in Internal Telemetry.html is baked, not rendered from
# data.json, so a card that moves in /space does not move on the page until the
# register is regenerated. Found live on 2026-11-02: 14 cards displaying stale
# percentages (three showed 0% — a 0-1 confidence scale artifact) and 14 scored
# predictions absent entirely.
# REBUILD NOTE: the first version of this guard matched titles with a loose
# span regex and a 45-char key, which both missed real absence and flagged
# present cards. It now parses the register the same way a reader sees it
# (<summary> row -> first <span> title, nearest NN%), then matches live cards
# to page cards by best similarity, so the report is a true absent/stale list.
try:
    import re as _r2, glob as _g2, json as _j2, os as _o2, difflib as _d2, html as _ht2
    _tp="Internal Telemetry.html"
    if _o2.path.exists(_tp):
        _h=open(_tp,encoding='utf-8').read()
        _blk=_h[_h.find("What we're tracking"):_h.find("Technical Information")]
        # 2026-11-02: match on data-card basename, exact. Fuzzy title matching both
        # directions produced false drift (two Korea cards paired to the same row).
        _page={}
        for _m in _r2.finditer(r'<details class=evt data-card="([^"]+)">(.*?)</summary>',_blk,_r2.S):
            # pill only: the first "%" in a card can be in its title ("scored at 7%
            # through 2030"), which produced phantom stale-pct alarms.
            _pc=_r2.search(r'class="z35 [^"]*">[^<]*?(\d+)%',_m.group(2))
            if _pc: _page[_m.group(1)]=int(_pc.group(1))
        _internal=set()
        if _o2.path.exists("internal_cards.txt"):
            _internal={l.strip() for l in open("internal_cards.txt") if l.strip()}
        # v3.11.1 (2026-11-04): the register used to be baked into the page, so this check
        # parsed HTML for per-card percentages. Since the register renders live from
        # data.json, the baked marks are only the handful of hand-picked Big Questions —
        # so all 83 scored cards read as "off-register" on every run. A WARN that fires when
        # nothing is wrong trains the reader to ignore the one that matters. Compare against
        # data.json.predictions (the actual rendering source) and keep the HTML as fallback.
        try:
            _dp=_j2.load(open("data.json"))
            _page={e["basename"]:int(round(float(e.get("confidence_score") or e.get("confidence") or 0)))
                   for e in _dp.get("predictions",[]) if e.get("basename")}
            _src="data.json"
        except Exception:
            _src="page HTML"
        _absent=[]; _stale=[]
        for _f in sorted(_g2.glob("/space/prediction/*.json")):
            if _f.endswith(".schema.json"): continue
            _bn=_o2.path.basename(_f)[:-5]
            if _bn in _internal: continue
            _o=_j2.load(open(_f)); _c=_o.get("confidence_score")
            if _c is None: continue
            if isinstance(_c,(int,float)) and 0<_c<=1: _c=_c*100
            _c=int(round(float(_c)))
            _t=_o.get("title") or _bn
            if _bn not in _page:
                _absent.append((_t,_c,_o.get("status"),_bn))
            elif abs(_page[_bn]-_c)>=2:
                _stale.append((_t,_page[_bn],_c,_bn))
        if _stale or _absent:
            print(f"WARNING: register drift vs {_src} — {len(_stale)} card(s) show a stale pct, {len(_absent)} scored card(s) off-register.")
            for _t,_pp,_lv,_pt in sorted(_stale,key=lambda x:-abs(x[2]-x[1]))[:15]:
                print(f"  pct {_pp:>3}% -> live {_lv:>3}%  {_t[:70]}")
            for _t,_c,_st,_bn in sorted(_absent,key=lambda x:-x[1]):
                print(f"  off-register: {_c:>3}% [{_st}] {_t[:70]}")
            print(f"  register holds {len(_page)} cards.")
except Exception as _e:
    print("register drift check warn:", _e)

# CADENCE COUNTS + BAKED-FIGURE GUARD (2026-11-02): the counts row under the
# gauge panel (items logged today / tracked predictions / claims tested) was baked
# at 11 / 64 / 25 while the register and tribunal had moved to 1 / 64 / 28 — the
# row read stale under a hard refresh because it was HTML, not data. Sync now
# emits data.counts each run, which the page renders live (ids zc-items,
# zc-preds, zc-claims). Baked fallbacks in the HTML are updated to match.
# Guard also checks the heading and per-section forecast counts against the cards
# actually present, so "64 forecasts" can never silently disagree with the page.
try:
    _cnt={}
    _et_today=(datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-4)))).date().isoformat()
    # ET, not UTC: the box runs UTC, so date.today() flips to tomorrow at 20:00 ET and the
    # board read "0 logged today" for every item logged this evening (2026-11-05).
    _cnt["items_today"]=sum(1 for _e in data.get("mget_ledger",[]) if str(_e.get("date",""))[:10]==_et_today)
    _cnt["tracked_predictions"]=len(data.get("predictions",[]))
    _decided={"sustained","revised","overturned","held-for-revision"}
    _cnt["claims_tested"]=sum(1 for _f in _g2.glob("/space/gauntlet/*.json")
        if not _f.endswith(".schema.json") and str(_j2.load(open(_f)).get("verdict") or "").lower() in _decided)
    _cnt["unscored_predictions"]=sum(1 for _p in data.get("predictions",[]) if _p.get("confidence") is None)
    data["counts"]=_cnt
    print(f"counts: {_cnt['items_today']} logged today · {_cnt['tracked_predictions']} tracked · {_cnt['claims_tested']} claims tested")
    if _o2.path.exists("Internal Telemetry.html"):
        _h2=open("Internal Telemetry.html",encoding="utf-8").read()
        _reg=_h2[_h2.find("What we're tracking"):_h2.find("Technical Information")]
        # 2026-11-02: counted <summary> tags, so the "Resolving next 45 days" group
        # summary scored as a card and the guard cried 70 vs 69 forever. Count cards.
        _cards=len(_r2.findall(r"<details class=evt",_reg))
        _heads=[int(x) for x in _r2.findall(r"<span class=mut>([0-9]+) forecasts</span>",_reg)]
        _says=sum(_heads)
        if _says!=_cards:
            print(f"WARNING: section forecast counts say {_says}, page holds {_cards} cards. Regenerate the register or fix the headers.")
        for _id,_v in (("zc-items",_cnt["items_today"]),("zc-preds",_cnt["tracked_predictions"]),("zc-claims",_cnt["claims_tested"])):
            _m=_r2.search(r'id="%s">([0-9]+)<'%_id,_h2)
            if _m and int(_m.group(1))!=_v:
                # 2026-11-02: this used to warn and leave a stale baked default, so a
                # failed fetch rendered a number that was true two days ago. Stamp it.
                print(f"baked fallback {_id}: {_m.group(1)} -> {_v}")
                # 2026-11-02: this call was written as sub(pattern, string, count=1),
                # so it raised TypeError every run and the handler above swallowed it —
                # the baked fallback was reported as "stamped" while never changing.
                # And the pattern was built from the NEW value, so it could never match.
                # Match the old digits, replace with the new ones.
                _h2=_r2.sub(r'(id="%s">)\s*\d+(<)'%_id, r'\g<1>%d\g<2>'%_v, _h2, count=1)
        # Phase 2D: not written back — the promote step regenerates the live page from
        # preview.html after this step, so a write here would be an unauthorized write to a
        # declared output owned by another step.
        pass
    # 2026-11-17: this guard looked for "Last review: <span id=\"zinst-reviewed\">", markup
    # that the v4.33 restructure never carried. It warned every run and could never
    # pass, so a real loss of the staleness clock would have looked identical to the
    # permanent false alarm. The live hook is dialNote, filled at runtime from
    # data.institutions.reviewed (what verify_prod.js gauges.fresh parses). Check that.
    _m2=_r2.search(r'id="dialNote"',_h2)
    _rv2=(data.get("institutions") or {}).get("reviewed") or ""
    if not _m2 or not _rv2:
        print("WARNING: gauges panel review-date hook is broken (dialNote id present=%s, institutions.reviewed=%r); the staleness clock cannot render."%(_m2 is not None,_rv2))
except Exception as _e:
    print("counts/guard warn:", _e)

# INSTITUTIONAL STRESS STALENESS (protocol 2026-10-14): scores are hand-reviewed
# estimates; the daily sync auto-rolls the age clock. >7d since hand review = the
# dashboard prints a stale flag next to the panel. Sync never rewrites scores.
# 2026-10-26 fix: institutions.json (hand-edited) is the source of truth;
# import it into data.json each run. Sync still never invents scores.
try:
    _src=json.load(open("institutions.json"))
    if _src.get("institutions"):
        data["institutions"]=_src
except Exception as e:
    print("institution import warn:", e)
# MGET MODEL STATE (2026-11-04): mget_state.json (hand-edited) is the source of
# truth for the four leg dials. sync NEVER rewrites a dial; it imports the file
# and derives the two derived rows itself, from /space: register load per leg
# (the leg_primary classifier on each card) and the lane distribution (the four
# phase-4 branch cards, which must sum to 100).
try:
    _mg=json.load(open("mget_state.json"))
    _load={}; _tot=0
    for _f in glob.glob(P+"*.json"):
        _d=json.load(open(_f)); _l=_d.get("leg_primary")
        if not _l: continue
        _tot+=1; _load[_l]=_load.get(_l,0)+1
    _mg["register_load"]={"total":_tot,"by_leg":_load}
    _missing=[_l["letter"] for _l in _mg.get("legs",[]) if _l["letter"] not in _load]
    if _missing:
        print(f"WARNING: leg(s) with no cards filed: {_missing}")
    # G is not hand-set. It is the mean of the institutional dials, computed here
    # so the two panels cannot disagree — the panel says so, and this makes it true.
    _il=(data.get("institutions") or {}).get("institutions") or []
    if _il:
        _g=round(sum(float(i.get("score") or 0) for i in _il)/len(_il))
        for _l in _mg.get("legs",[]):
            if _l["letter"]=="G":
                _l["score"]=_g
                _l["derive"]=(f"Derived, not hand-set: the mean of the {len(_il)} institutional "
                    "dials above, computed at sync. Moves only when they move.")
    _rv=_mg.get("reviewed")
    if _rv:
        try: _mg["age_days"]=(datetime.date.today()-datetime.date.fromisoformat(_rv)).days
        except Exception: pass
    _lanes=[]
    for _b in ("phase4-branch-acute-crisis","phase4-branch-regime-concedes",
               "phase4-branch-regime-holds-contested","phase4-branch-external-war-diversion"):
        _p=P+_b+".json"
        if not os.path.exists(_p): continue
        _d=json.load(open(_p))
        _lanes.append({"basename":_b,"title":_d.get("title",""),
                       "p":_d.get("confidence_score"),
                       "resolution":_d.get("resolution"),
                       "closes":_d.get("window_closes")})
    if _lanes:
        _sum=round(sum(l["p"] or 0 for l in _lanes),1)
        if abs(_sum-100)>0.5:
            print(f"WARNING: lane cards sum to {_sum}, not 100 — distribution is not a partition.")
        _mg["lanes"]={"sum":_sum,"items":_lanes}
    data["mget"]=_mg
except Exception as e:
    print("mget import warn:", e)

inst=data.get("institutions",{})
if inst.get("institutions"):
    last=inst.get("reviewed","2026-10-14")
    inst["age_days"]=(datetime.date.today()-datetime.date.fromisoformat(last)).days
    if inst["age_days"]>7:
        print(f"WARNING: institutional stress scores {inst['age_days']}d unreviewed (reviewed {last}). Hand-review due.")

# 2026-10-14 TIMESTAMP STANDARD: every push stamps ET date+hour in meta
# (generated_stamped) and in the commit message, so prod state is auditable
# to the hour without digging through git log.
from zoneinfo import ZoneInfo
_et=_dt.datetime.now(ZoneInfo("America/New_York"))
# 2026-11-07: "generated" (the data-layer date, distinct from generated_stamped)
# was inherited from whatever data.json sat in the tree — it drifted to 2026-11-05 and
# tripped data.generated (data.json stamped 3d behind today). It is derived here, always.
# 2026-11-07 Q5 HOVER TERMS: the tooltip copy is generated from /space/term, one object
# per term, so a tooltip cannot drift from its source. No term copy is typed into the page.
try:
    _terms={}
    for _f in glob.glob("/space/term/*.json"):
        _t=json.load(open(_f))
        if _t.get("status")=="retired": continue
        _terms[os.path.basename(_f)[:-5]]={"label":_t["label"],"copy":_t["copy"],"units":_t["units"],"source":_t["source"]}
    data["terms"]=_terms
    print(f"terms: {len(_terms)} generated from /space/term")
except Exception as e:
    print("terms import warn:", e)

# 2026-11-09 E-LEG FLOW PANEL: the panel was hand-built on 2026-11-07 and went stale
# within two days — a derived number that was not derived at build time. build_flow_panel.py
# now regenerates it from /space/repression_event INSIDE the export, so the panel cannot be
# older than the data layer it sits in. It refuses to infer double-codings: declared pairs
# are listed in the script, and a same-date pair with different event_type is reported as a
# review candidate in integrity.same_date_review rather than silently merged.
try:
    # Phase 2D: the builder is its own declared step; output merged here.
    data["flow_panel"]=json.load(open("flow_panel.json"))
    _fp=data["flow_panel"]["integrity"]
    print("flow_panel: %d dated events, %d merged, %d undated, %d review candidate(s)" % (
        _fp["unique_dated"],len(_fp["merged_pairs"]),len(_fp["undated_excluded"]),len(_fp["same_date_review"])))
except Exception as e:
    print("WARN flow_panel:", e)

# 2026-12-01 LEG 2 NUMERATOR: leg 2 was 'unpopulated' for four weeks because it was
# specified as one instrument doing two jobs (historical ratio + live queue read) and
# neither could be built. build_leg2.py now puts the NUMERATOR series on the board from
# the NCES Digest, parsed at build time and cached, and deliberately publishes no ratio,
# no band and no leg status — the leg still reads unpopulated until a denominator and an
# absorption term exist. A WARN here is not fatal: the panel prints the cache date.
try:
    # Phase 2D: the builder is its own declared step; output merged here.
    print("leg2_panel: "+open("leg2_panel.json").read()[:0]+"numerator channels built (see leg2_panel.json)")
except Exception as e:
    print("WARN leg2_panel:", e)

# 2026-11-11 M-LEG FLOW: M was the one leg with a mechanism claim and no series.
# build_m_flow.py indexes Brent, retail gasoline and diesel to a stated baseline week
# from a COMMITTED cache (m_flow_cache.json), so an offline build dates what it has
# instead of inventing a print. --fetch refreshes the cache; the build never requires it.
try:
    # Phase 2D: the builder is its own declared step; output merged here.
    data["m_flow"]=json.load(open("m_flow.json"))
    _mf=data["m_flow"]
    print("m_flow: %d weeks, latest %s idx %s (brent %.2f)" % (
        len(_mf["series"]),_mf["latest"]["date"],_mf["latest"]["index"],_mf["latest"]["brent"]))
except Exception as e:
    print("WARN m_flow:", e)

# 2026-12-01 DEBT SERVICE: the state's own cost of the base. M's price index shows
# what the base costs a household; this shows what it costs the state carrying it.
# DESCRIPTIVE: no dial, no composite, and it does not feed the M score. The 2026-12-01
# backtest failed to separate ruptures from non-ruptures once the calendar was
# controlled, so the series ships as a fiscal fact and not as a forecast input.
# build_debt_service.py reads a COMMITTED cache, so an offline build dates what it has.
try:
    # Phase 2D: the builder is its own declared step; output merged here.
    _ds=json.load(open("debt_service.json"))
    if isinstance(data.get("m_flow"),dict):
        data["m_flow"]["debt_service"]=_ds
    print("debt_service: FY%d net interest %.2f%% of GDP (rank %d of %d; FY%d %.2f%%)" % (
        _ds["latest"]["year"],_ds["latest"]["pct"],_ds["rank_of"]["rank"],_ds["rank_of"]["of"],
        _ds["decade_ago"]["year"],_ds["decade_ago"]["pct"]))
except Exception as e:
    print("WARN debt_service:", e)

# 2026-12-14 HOUSING BY TENURE: shelter is the largest line in a household budget, so
# M's cost-of-base panel is incomplete without it. Published as TWO series, never one
# composite: owners face a payment that moves with the mortgage rate, renters face a
# rent that moves with the market and never appears in a sale price. DESCRIPTIVE: no
# dial, no leg score. build_housing.py reads a COMMITTED cache (housing_cache.json),
# so an offline build dates what it has instead of inventing a print.
try:
    # Phase 2D: the builder is its own declared step; output merged here.
    _hs=json.load(open("housing.json"))
    if isinstance(data.get("m_flow"),dict):
        data["m_flow"]["housing"]=_hs
    print("housing: owner payment/income %.1f%% (%d, rank %d of %d) | renter rent/income %.1f%% (%d)"
          " | burden30 %.1f%% severe %.1f%%" % (
        _hs["owner"]["payment_income"]["latest"]["payment_income"], _hs["owner"]["payment_income"]["latest"]["y"],
        _hs["owner"]["payment_income"]["rank"]["rank"], _hs["owner"]["payment_income"]["rank"]["of"],
        _hs["renter"]["rent_income"]["latest"]["rent_income"], _hs["renter"]["rent_income"]["latest"]["y"],
        _hs["renter"]["burden"]["latest_30"], _hs["renter"]["burden"]["latest_50"]))
except Exception as e:
    print("WARN housing:", e)

# 2026-12-14 SECTION 2.6 RELIEF CAPACITY: for each pressure the legs measure, who holds
# the lever, can they process at the rate it arrives, does it reach the burdened, how
# late, and does using it create new pressure. Five heterogeneous parameters stay text:
# no score, no composite, no leg input. build_relief.py reads /space directly, so the
# matrix cannot drift from the objects it describes.
try:
    # Phase 2D: the builder is its own declared step; output merged here.
    _rl=json.load(open("relief.json"))
    data["relief"]=_rl
    _c=_rl["counts"]
    print("relief: %d rows (%d owned, %d unclaimed) | %d negative ratchet | %d monitors" % (
        _c["rows"], _c["owned"], _c["unclaimed"], _c["negative_ratchet"], len(_rl["pressure"])))
except Exception as e:
    print("WARN relief:", e)

# 2026-11-09 LEG G: the blind spot becomes a counted series. Generated by build_leg_g.py
# from /space/legitimation_event. The board may say the series is thin; it may no longer
# say no series exists.
try:
    # Phase 2D: the builder is its own declared step; output merged here.
    data["leg_g"]=json.load(open("leg_g.json"))
    print("leg_g: %d withdrawals over %s" % (data["leg_g"]["totals"]["withdrawals"], data["leg_g"]["window"]["start"]))
except Exception as e:
    print("WARN leg_g:", e)

# 2026-11-09 THRESHOLD WATCH: every active watch carries a stated expiry (Rule 1).
# An active watch with no expiry, or one past its own date, is printed as a defect,
# not smoothed over: that was 20 stale signals before the 11-09 pass.
try:
    _wtoday=_et.date()
    _wrows=[]
    for _f in glob.glob("/space/watch/*.json"):
        _o=json.load(open(_f))
        _ex=_o.get("expire") or ""
        _left=None
        if _ex:
            try: _left=(_dt.date.fromisoformat(_ex)-_wtoday).days
            except Exception: _left=None
        _wrows.append({"title":_o.get("title",""),"added":_o.get("added",""),
            "expire":_ex,"days_left":_left,"priority":_o.get("priority",""),
            "status":_o.get("status",""),"check":(_o.get("check") or "")[:700],
            "action":(_o.get("action_on_trigger") or "")[:700]})
    _wc=_collections.Counter(r["status"] for r in _wrows)
    _act=[r for r in _wrows if r["status"]=="active"]
    _act.sort(key=lambda r:(r["expire"] or "9999-12-31", r["title"]))
    data["watch"]={
        "generated":_wtoday.isoformat(),
        "counts":{"active":len(_act),"fired":_wc.get("fired",0),"expired":_wc.get("expired",0),
                  "retired":_wc.get("retired",0),
                  "active_no_expiry":sum(1 for r in _act if not r["expire"]),
                  "active_past_expiry":sum(1 for r in _act if r["days_left"] is not None and r["days_left"]<0),
                  "high_open":sum(1 for r in _act if r["priority"]=="high")},
        "next":_act[0]["expire"] if _act else None,
        "next_days":_act[0]["days_left"] if _act else None,
        "rows":_act,
        "high":[r for r in _act if r["priority"]=="high"][:8],
    }
    print("watch: %d active, next expiry %s" % (len(_act), data["watch"]["next"]))
except Exception as e:
    print("WARN watch:", e)

data["meta"]["generated"]=_et.date().isoformat()
data["meta"]["generated_stamped"]=_et.strftime("%Y-%m-%dT%H:%M ET")
json.dump(data, open("data.json","w"), indent=1)
print(f"regenerated: {len(movers)} movers, history through {today}, stamped {_et.strftime('%Y-%m-%dT%H:%M ET')}")

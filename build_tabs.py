#!/usr/bin/env python3
"""build_tabs.py - restructure preview.html into the 7-tab board (v5 tab shell)."""
import os, re, shutil, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "preview.html")
raw = open(SRC, encoding="utf-8").read()

os.makedirs(os.path.join(HERE, "archive"), exist_ok=True)
bak = os.path.join(HERE, "archive", "preview-before-tabs-%s.html" % datetime.date.today())
if not os.path.exists(bak):
    shutil.copy2(SRC, bak)
    print("backup ->", os.path.basename(bak))

if 'class="tabs"' in raw:
    raise SystemExit("preview.html already tabbed - restore from archive before rebuilding")

head, body = raw.split("<body>", 1)
head += "<body>"

def find(s, start=0):
    i = body.find(s, start)
    if i < 0:
        raise SystemExit("landmark not found: %r" % s[:70])
    return i

def divblock(t, i):
    m = re.match(r"<div\b[^>]*>", t[i:])
    assert m, t[i:i+80]
    j = i + m.end()
    depth = 1
    for mm in re.finditer(r"<div\b|</div>", t[j:]):
        depth += 1 if mm.group(0) != "</div>" else -1
        if depth == 0:
            return j + mm.end()
    raise SystemExit("unbalanced div at %d" % i)

def detailblock(t, i):
    j = 1 + t.index(">", i)
    depth = 1
    for mm in re.finditer(r"<details\b|</details>", t[j:]):
        depth += 1 if mm.group(0) != "</details>" else -1
        if depth == 0:
            return j + mm.end()
    raise SystemExit("unbalanced details at %d" % i)

P = {}
P["intro"]   = find('<h2>What this board is measuring</h2>')
P["updates"] = find('<h2>Model updates</h2>')
P["daily"]   = find('<h2>1 \u00b7 Daily Read</h2>')
P["record"]  = find('<h2>The record \u2014')
P["watch"]   = find('<h2>The watch \u2014')
P["mget"]    = find('<h2>2 \u00b7 The MGET model')
P["micro22"] = find('<div class="subhead jtarget" id="sec-2-2">')
P["dials23"] = find('<div class="subhead jtarget" id="sec-2-3">')
P["flow24"]  = find('<div class="subhead jtarget" id="sec-2-4">')
P["grid3"]   = find('<div class="grid3">', P["flow24"])
P["m24a"]    = find('<div class="subhead jtarget" id="sec-2-4-m-series">')
P["e24b"]    = find('<div class="subhead">2.4b')
P["g24g"]    = find('<div class="panel" id="sec-2-4-g"')
P["d24c"]    = find('<div class="subhead jtarget" id="sec-2-4-d">')
P["sub25"]   = find('<h2 id="sec-2-5">')
P["sub26"]   = find('<h2 id="sec-2-6">')
P["abs"]     = find('<h2>3 \u00b7 Absorption velocity</h2>')
P["reffold"] = find('<div class="note">Sections 4, 5 and 7 are reference material')
P["cov4"]    = find('">4 \u00b7 Institutional coverage')
P["cov4"]    = body.rfind('<details class="fold">', 0, P["cov4"])
P["reg5"]    = find('">5 \u00b7 Registers')
P["reg5"]    = body.rfind('<details class="fold">', 0, P["reg5"])
P["led6"]    = find('<h2>6 \u00b7 MGET wire ledger</h2>')
P["dict7"]   = find('">7 \u00b7 Data dictionary')
P["dict7"]   = body.rfind('<details class="fold">', 0, P["dict7"])
P["chg8"]    = find('<h2>8 \u00b7 Change log</h2>')
P["bel9"]    = find('<h2 id="0">9 \u00b7 What we learned')
wrapclose    = find('\n</div>\n<script>', P["bel9"])

p36 = find('<h3 class="subhead" style="margin-top:22px">3.6 \u00b7 Instrument register')
p36 = body.rfind('<details class="fold">', 0, p36)
e36 = detailblock(body, p36)

def sl(a, b):
    return body[a:b].strip("\n")

BL = {}
BL["intro"]   = sl(P["intro"], P["updates"])
BL["updates"] = sl(P["updates"], P["daily"])
BL["daily"]   = sl(P["daily"], P["record"])
BL["record"]  = sl(P["record"], P["watch"])
BL["watch"]   = sl(P["watch"], P["mget"])
BL["s21"]     = sl(find('<div class="subhead">2.1 Macro'), P["micro22"])
BL["s22"]     = sl(P["micro22"], P["dials23"])
BL["s23"]     = sl(P["dials23"], P["flow24"])
BL["flowintro"] = sl(P["flow24"], P["grid3"])
BL["m24a"]    = sl(P["m24a"], P["e24b"])
BL["e24b"]    = sl(P["e24b"], P["g24g"])
BL["g24g"]    = sl(P["g24g"], P["d24c"])
BL["d24c"]    = sl(P["d24c"], P["sub25"])
BL["s25"]     = sl(P["sub25"], P["sub26"])
BL["s26"]     = sl(P["sub26"], P["abs"])
BL["abs"]     = sl(P["abs"], P["reffold"])
BL["cov4"]    = sl(P["cov4"], P["reg5"])
BL["reg5"]    = sl(P["reg5"], P["led6"])
BL["led6"]    = sl(P["led6"], P["dict7"])
BL["dict7"]   = sl(P["dict7"], P["chg8"])
BL["chg8"]    = sl(P["chg8"], P["bel9"])
BL["bel9"]    = sl(P["bel9"], wrapclose)
BL["s36"]     = body[p36:e36]

cut = BL["abs"].find('<details class="fold"><summary>\n<h3 class="subhead" style="margin-top:22px">3.6')
assert cut > 0
BL["abs"] = (BL["abs"][:cut] +
  '<div class="note">3.6 \u2014 the instrument register, which is the evidence for the structure legs \u2014 now sits on <b>Tab 5, T &amp; Structure</b>. It was not cut; it moved to the tab that shows what each leg can actually see.</div>')

grid_end = divblock(body, P["grid3"])
g = body[P["grid3"]:grid_end]
pos = g.find(">") + 1
cards = []
while True:
    i = g.find('<div class="panel', pos)
    if i < 0:
        break
    e = divblock(g, i)
    cards.append(g[i:e])
    pos = e
assert len(cards) == 3, len(cards)
M_CARD, G_CARD, E_CARD = cards
BL["rates_note"] = sl(grid_end, P["m24a"])

BL["flowintro"] = (BL["flowintro"]
  .replace("<b>These are the same readings as the 2.1 row</b>, printed here at the resolution where they can be read: the row is the summary, this is the working.",
           "<b>These are the same readings as the score row on Tab 1</b>, printed at the resolution where they can be read: Tab 1 is the summary, each leg tab is the working.")
  .replace("Nothing below is typed in.", "Nothing on a leg tab is typed in.")
  .replace("<b>Three of the four legs can carry a rate. T cannot.</b>", "<b>Three of the four legs can carry a rate. T cannot, and has no gauge by design \u2014 see Tab 5.</b>"))
BL["s21"] = BL["s21"].replace("Detail and disclosers at 2.4.", "Detail and disclosers on the M, G and E tabs.")
open(os.path.join(HERE, "_blocks.json"), "w").write("{}")
import pickle
BL["_M"], BL["_G"], BL["_E"] = M_CARD, G_CARD, E_CARD
pickle.dump(BL, open(os.path.join(HERE, "_blocks.pkl"), "wb"))
open(os.path.join(HERE, "_head.html"), "w", encoding="utf-8").write(head)
open(os.path.join(HERE, "_tail.html"), "w", encoding="utf-8").write(body[wrapclose:])
print("blocks extracted OK", {k: len(v) for k, v in BL.items()})

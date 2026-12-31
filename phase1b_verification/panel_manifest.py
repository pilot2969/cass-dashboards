#!/usr/bin/env python3
"""Descriptive panel manifest and stable assertion mapping (Phase 1B item 5).

Descriptive, not prescriptive: it records, for each panel the board shows, which data.json
key(s) it reads, which verification assertion identifiers currently refer to it, and where
no assertion exists. Assertion identifiers are read off a live prepush run of
verify_prod.js (same parsing as phase1a_verification/assertion_inventory.py).
usage: panel_manifest.py [--out=PANEL_MANIFEST.json] [--map=ASSERTION_MAP.json]
"""
import json, re, subprocess, sys, os, collections

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def arg(n, d):
    for a in sys.argv[1:]:
        if a.startswith("--" + n + "="): return a.split("=", 1)[1]
    return d

r = subprocess.run(["node", os.path.join(REPO, "verify_prod.js"), "--mode=prepush"], cwd=REPO, capture_output=True, text=True)
counts = collections.OrderedDict()
for line in r.stdout.splitlines():
    m = re.match(r"^\[(PASS|WARN|FAIL)\] (\S+)\s+(.*)$", line)
    if not m: continue
    st, aid, msg = m.groups()
    base = aid.split(":")[0]
    c = counts.setdefault(base, {"PASS": 0, "WARN": 0, "FAIL": 0, "instances": []})
    c[st] += 1; c["instances"].append(aid)

# panel -> data keys -> assertion id prefixes (as the gate names them)
PANELS = [
 ("todays_movements", ["movers", "counts"], ["data.generated", "register.piles"]),
 ("register", ["predictions", "counts"], ["register.count", "register.class", "register.piles", "data.predictions_unique", "record.rows", "record.mech", "record.strip", "record.unique", "record.close", "record.close_consistent", "record.expiry_not_promoted", "record.reconcile", "record.eligibility", "calendar.present"]),
 ("daily_read", ["daily_read"], ["dailyread.live", "dailyread.edition", "dailyread.fresh", "dailyread.summary", "dailyread.cue", "dailyread.nostamp", "dailyread.headerline"]),
 ("mget_ledger", ["mget_ledger", "mget"], ["ledger.groups", "ledger.dated", "ledger.lead", "ledger.deduped", "ledger.fresh", "obs.*"]),
 ("leg_g (legitimation flow)", ["leg_g"], ["macro.leg_g.split", "macro.leg_g.series", "macro.leg_g.rate", "macro.leg_g.rate_def", "macro.leg_g.present", "macro.leg_g.anchor"]),
 ("flow_panel", ["flow_panel"], ["flow_panel.fresh", "flow_panel.reconcile", "flow_panel.dedupe", "flow_panel.review", "flow.m.bars", "flow.gauges"]),
 ("m_flow", ["m_flow"], ["stock.mean", "gauges.live", "gauges.fresh"]),
 ("relief", ["relief"], ["relief.service", "relief.vector", "relief.nocomposite", "relief.unclaimed", "relief.noleg", "relief.nodial", "relief.monitors"]),
 ("housing", [], ["housing.service", "housing.series", "housing.read", "housing.nodial", "housing.split", "housing.noleg"]),
 ("debt_service", [], ["debt.service", "debt.series", "debt.read", "debt.nodial", "debt.rank", "debt.noleg"]),
 ("leg2", [], ["leg2.channels", "leg2.channels_series", "leg2.series", "leg2.trend", "leg2.noclaim", "leg2.noband", "leg2.missing", "leg2.missing_prose", "leg2.independent", "leg2.render", "leg2.noclaim_render", "leg2.missing_render", "leg2.table_render", "leg2.nodial"]),
 ("watch", ["watch"], ["watch.present", "watch.rows", "watch.count", "watch.dated", "watch.next"]),
 ("anchors", [], ["anchors.provenance", "anchors.gap", "anchors.g_identity", "anchors.gap_label"]),
 ("institutions", ["institutions"], []),
 ("macro_forecast", ["macro_forecast"], ["bigquestions.match"]),
 ("terms / dictionary", ["terms"], ["dict.entries", "docs.hover_terms", "docs.hover_terms_def", "docs.dictionary"]),
 ("changelog", [], ["docs.changelog", "docs.changelog_fresh", "docs.logcount"]),
 ("navigation / chrome", [], ["nav.integrity", "deploy.no-staging-furniture", "promote.prose", "source.committed"]),
]

def expand(pats):
    ids = []
    for p in pats:
        if p.endswith("*"): ids += [k for k in counts if k.startswith(p[:-1])]
        elif p in counts: ids.append(p)
    return sorted(set(ids))

panels = []
for name, keys, pats in PANELS:
    got = expand(pats)
    panels.append({"panel": name, "data_keys": keys, "assertion_ids": got,
                   "assertions": len(got), "covered": bool(got)})

data_keys = list(json.load(open(os.path.join(REPO, "data.json"))).keys())
claimed = set(k for p in panels for k in p["data_keys"])
unclaimed = [k for k in data_keys if k not in claimed]

# assertions that name no panel in this table
used = set(i for p in panels for i in p["assertion_ids"])
unmapped = sorted(k for k in counts if k not in used)

doc = {"version": "1.0", "date": "2026-12-31", "producer": "phase1b_verification/panel_manifest.py",
       "gate_exit": r.returncode, "gate_summary": [l for l in r.stdout.splitlines() if l.strip()][-1],
       "note": "Descriptive only. Lists what the gate asserts per panel today; an empty assertion_ids list means no assertion names that panel.",
       "panels": panels,
       "data_keys_not_claimed_by_any_panel": unclaimed,
       "assertion_ids_not_mapped_to_a_panel": unmapped}
json.dump(doc, open(arg("out", "panel_manifest.json"), "w"), indent=1)
amap = {"version": "1.0", "date": "2026-12-31", "mode": "prepush",
        "stable_id_rule": "identifier printed by verify_prod.js: base id, plus ':file' suffix for per-page instances",
        "ids": {k: {"PASS": v["PASS"], "WARN": v["WARN"], "FAIL": v["FAIL"], "instances": v["instances"]} for k, v in counts.items()}}
json.dump(amap, open(arg("map", "assertion_map.json"), "w"), indent=1)
print("panels", len(panels), "covered", sum(1 for p in panels if p["covered"]), "of", len(panels))
print("data keys unclaimed:", unclaimed)
print("assertions unmapped:", unmapped)
print("ids", len(counts), "instances", sum(c["PASS"] + c["WARN"] + c["FAIL"] for c in counts.values()))

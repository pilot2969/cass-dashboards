#!/usr/bin/env python3
"""Phase 2E — legitimate end-to-end forecast update propagation, isolated synthetic fixture.

One eligible unresolved prediction card, changed the way a real wire run changes a card,
in a COPY of the pinned bundle that is re-sealed and pinned by its OWN digest (never the
production pin): confidence_score 55 -> 80 and resolution unresolved -> HIT, dated
2026-12-31. The production bundle is untouched.

Three builds on the fixture:

  P  as_of 2026-12-31   — the same day as the pinned baseline. Shows what propagates into
                          data.json (the card's resolved fields, confidence, derived
                          counts) and what does NOT: the day's history point was already
                          recorded at 55, and a same-day re-assessment does not rewrite a
                          recorded point. Rows unchanged by the edit stay byte-identical.
  Q  as_of 2027-01-01   — a new synthetic day. Every tracked series appends one point:
                          the edited card records its RE-ASSESSED value (80), and the other
                          87 record their prior value CARRIED FORWARD.
  Q2 as_of 2027-01-01, seeded from Q — a second build on the same day. No second point for
                          the same day (idempotent), outputs identical to Q.

Semantics preserved: one assessment recorded per series per day; a repeated assessment on
a new day appends; carried-forward is an explicit appended value, never silence; a
same-day repeat is not a new assessment.
"""
import hashlib, json, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "phase2d_verification"))
import replay3 as R
import input_bundle as IB

CARD = "2026-11-05-hegseth-out-before-120th-congress"
NEW_SCORE = 80
TMP = "/tmp/cass-2e-propagation"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def seal(mut):
    mp = os.path.join(mut, "bundle_manifest.json")
    mm = json.load(open(mp))
    for rel, rec in mm["files"].items():
        b = open(os.path.join(mut, rel), "rb").read()
        rec["sha256"] = sha(b); rec["bytes"] = len(b)
    for e in mm["entries"]:
        b = open(os.path.join(mut, e["path"]), "rb").read()
        e["sha256"] = sha(b); e["bytes"] = len(b)
    body = {k: mm[k] for k in ("files", "collections")}
    mm["bundle_digest"] = sha(json.dumps(body, sort_keys=True).encode())
    json.dump(mm, open(mp, "w"), indent=1, sort_keys=True)
    return IB.verify(mut)["bundle_digest"]


shutil.rmtree(TMP, ignore_errors=True)
os.makedirs(TMP)
mut = os.path.join(TMP, "bundle")
shutil.copytree(R.BUNDLE, mut)
card_path = os.path.join(mut, "space/prediction", CARD + ".json")
card = json.load(open(card_path))
before = {k: card.get(k) for k in ("resolution", "resolution_date", "status", "confidence_score")}
card["resolution"] = "HIT"
card["resolution_date"] = "2026-12-31"
card["status"] = "confirmed"
card["confidence_score"] = NEW_SCORE
json.dump(card, open(card_path, "w"), indent=1, ensure_ascii=False)
MUT_DIGEST = seal(mut)

base = R.run_once(R.BUNDLE, os.path.join(TMP, "base"), R.BUNDLE_DIGEST, run_gates=False)
P = R.run_once(mut, os.path.join(TMP, "P"), MUT_DIGEST, run_gates=True)
Q = R.run_once(mut, os.path.join(TMP, "Q"), MUT_DIGEST, run_gates=True, as_of="2027-01-01")
Q2 = R.run_once(mut, os.path.join(TMP, "Q2"), MUT_DIGEST, run_gates=True, as_of="2027-01-01",
                seed_from=os.path.join(TMP, "Q", "repo"))


def load(run, name):
    return json.load(open(os.path.join(run["sandbox"], "repo", name)))


out = {"card": CARD, "card_before": before, "card_after": {k: card.get(k) for k in before},
       "production_pin": R.BUNDLE_DIGEST, "synthetic_bundle_digest": MUT_DIGEST,
       "synthetic_is_not_production": MUT_DIGEST != R.BUNDLE_DIGEST}

# --- P: data.json propagation, same day ----------------------------------------------
dp, db = load(P, "data.json"), load(base, "data.json")
ep = next(p for p in dp["predictions"] if p["basename"] == CARD)
eb = next(p for p in db["predictions"] if p["basename"] == CARD)
out["P_data_json"] = {
    "exit_code": P["exit_code"], "gate_summary": (P["gates"][-1] or {}).get("summary") if P["gates"] else None,
    "gate_fails": (P["gates"][-1] or {}).get("fails") if P["gates"] else None,
    "before": {k: eb.get(k) for k in ("resolution", "resolution_date", "status", "confidence")},
    "after": {k: ep.get(k) for k in ("resolution", "resolution_date", "status", "confidence")},
    "counts_before": db.get("counts"), "counts_after": dp.get("counts"),
    "rows_changed": sum(1 for p in dp["predictions"]
                        if p != next((q for q in db["predictions"] if q["basename"] == p["basename"]), None)),
}
hp, hb = load(P, "history.json")["points"], load(base, "history.json")["points"]
out["P_history"] = {
    "series_changed": sum(1 for k in hp if hp[k] != hb.get(k)),
    "card_series_after": hp[CARD][-2:], "card_series_before": hb[CARD][-2:],
    "same_day_point_not_rewritten": hp[CARD][-1] == hb[CARD][-1] == ["2026-12-31", 55]}

# --- Q: new synthetic day -------------------------------------------------------------
hq, hq2 = load(Q, "history.json")["points"], load(Q2, "history.json")["points"]
card_new = hq[CARD][-1]
others_appended = [k for k in hq if k != CARD and hq[k][-1][0] == "2027-01-01"]
carried = [k for k in others_appended if hq[k][-1][1] == hq[k][-2][1]]
out["Q_new_day"] = {
    "exit_code": Q["exit_code"], "gate_summary": (Q["gates"][-1] or {}).get("summary") if Q["gates"] else None,
    "gate_fails": (Q["gates"][-1] or {}).get("fails") if Q["gates"] else None,
    "card_last_point": card_new, "card_prior_point": hq[CARD][-2],
    "card_reassessed": card_new == ["2027-01-01", NEW_SCORE],
    "series_total": len(hq),
    "series_appended_on_new_day": sum(1 for k in hq if hq[k][-1][0] == "2027-01-01"),
    "other_series_appended_carried_forward": len(carried),
    "prior_points_preserved": all(hb[k] == hq[k][:len(hb[k])] for k in hb),
    "series_len_before": len(hb[CARD]), "series_len_after": len(hq[CARD])}

# --- Q2: same-day repeat, seeded from Q ----------------------------------------------
out["Q2_same_day_repeat"] = {
    "exit_code": Q2["exit_code"],
    "history_identical": sha(open(os.path.join(Q2["sandbox"], "repo", "history.json"), "rb").read())
                        == sha(open(os.path.join(Q["sandbox"], "repo", "history.json"), "rb").read()),
    "no_duplicate_same_day_point": all(len([p for p in hq2[k] if p[0] == "2027-01-01"]) <= 1 for k in hq2),
    "outputs_digest_equal": Q2["outputs_digest"] == Q["outputs_digest"],
    "history_series_len": len(hq2[CARD])}

ok = (out["synthetic_is_not_production"]
      and out["P_data_json"]["after"]["resolution"] == "HIT"
      and out["P_data_json"]["after"]["resolution_date"] == "2026-12-31"
      and out["P_data_json"]["after"]["confidence"] == NEW_SCORE
      and out["P_history"]["same_day_point_not_rewritten"]
      and out["P_history"]["series_changed"] == 0
      and out["Q_new_day"]["card_reassessed"]
      and out["Q_new_day"]["prior_points_preserved"]
      and out["Q_new_day"]["other_series_appended_carried_forward"] == out["Q_new_day"]["series_total"] - 1
      and out["Q2_same_day_repeat"]["history_identical"]
      and out["Q2_same_day_repeat"]["outputs_digest_equal"])
out["as_expected"] = ok
out["exit_code"] = 0 if ok else 1
json.dump(out, open(os.path.join(HERE, "propagation.json"), "w"), indent=1, default=str)
print(json.dumps(out, indent=1, default=str)[:3000])
sys.exit(out["exit_code"])

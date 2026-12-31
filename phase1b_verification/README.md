# Phase 1B — gate integration, eligibility pin, evidence

On the isolated review branch `rool/phase1a-verification-foundation` (Phase 1A work is the
parent commit). No production modification, no deploy, no merge.

- `../eligibility_exclusions.json` — the pinned, versioned eligibility exclusion list
  (item 2). Rule unchanged; the gate verifies its digest before reconciling.
- `verify_prod.js` — adds two assertions, both non-overridable and fail-closed:
  `record.eligibility` (pinned list, digest) and `record.reconcile` (data.json
  predictions[] vs /space/prediction, field by field). No flag, env var or argument skips
  them; a missing list, list digest or source is a FAIL.
- `gate_tests.py` — ten negative tests against the integrated gate (item 3).
- `panel_manifest.py` — descriptive panel manifest and stable assertion mapping (item 5).
- `baseline_equivalence.py` — controlled baseline equivalence vs the Phase 1A baseline (item 6).
- `inventory_inputs_v2.py` — extended dependency inventory: dynamic path constants,
  external inputs, network sources/responses, caches, eligibility configuration (item 7).
- `producer_cadence_recommendations.json` + `producer_cadence_evidence.json` — recommendations
  for PI approval, and the PENDING_BOUND / seven-state resolution (item 8).

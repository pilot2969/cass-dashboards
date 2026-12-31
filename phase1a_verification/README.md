# Phase 1A — verification foundation

Isolated review branch `rool/phase1a-verification-foundation`, cut from prod `e5f05c2b`.
No production modification, no deploy, no merge.

- `reconcile_records.py` — record-level reconciliation of `data.json` predictions[] against
  `/space/prediction` under the existing eligibility rule (`internal_cards.txt`).
- `neg_tests.py` — the five negative tests (missing, duplicate, unexpected, altered,
  equal-count substitution) against the gate and against the reconciliation.
- `inventory_inputs.py` — input dependency inventory: each builder's `/space` collections,
  external files, caches, network sources, repo files, with digests.
- `make_baseline.py` — the controlled immutable comparison baseline (fixed commit, per-file
  and rolled digests).
- `assertion_inventory.py` — assertion counts by stable identifier per gate mode.
- `producer_update_contract.json`, `producer_declarations.json`,
  `producer_update_check.py` — bounded expected-producer-update contract.

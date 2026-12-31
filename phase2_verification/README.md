# Phase 2A — immutable input capture

- `snapshot_store.py` — take/verify a content-addressed snapshot: per-file sha256 and rolled
  collection digest, verified collection membership, external files, repo caches, bounded
  network capture (a failure is recorded NOT CAPTURED, never substituted), effective config.
  Objects are stored once under `objects/sha256/<aa>/<digest>` in the external store
  (`/rool-drive/CASS-Pipeline-Snapshots`), outside the repo and outside `/space`.
- `phase2a_negative_tests.py` — same-size mutation with mtime preserved, membership add,
  membership remove, restore from store, clean re-verify. All on a /tmp copy of /space.
- `phase2a_snapshot_manifest_20261231.json` — the manifest of the 2026-12-31 snapshot.
- `phase2a_negative_tests.json` — the test results.

A snapshot is immutable: verification compares the live tree against the manifest and
never reads mtime as evidence of content (R04).

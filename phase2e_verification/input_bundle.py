#!/usr/bin/env python3
"""P2C-P05 — a single pinned, recoverable input bundle.

One directory holding every input a cache-fed offline build reads:
  space/<collection>/<file>     8 verified source collections (from the 2A v1.1 snapshot)
  repo/<relative path>          16 caches (the effective input when building offline)
  config/<name>                 4 effective-configuration files incl. the authorization record
  external/portwatch_chokepoints.csv
plus bundle_manifest.json: sha256 + byte count for every file, rolled digest per collection,
the source digest each file was restored from, and the bundle's own digest.

  input_bundle.py --build DIR
  input_bundle.py --verify DIR
  input_bundle.py --restore DIR --to DEST
"""
import hashlib, json, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "phase2_verification"))
import snapshot_store as S

STORE = "/rool-drive/CASS-Pipeline-Snapshots"
SNAP_MANIFEST = os.path.join(STORE, "runs/20261231T212455Z-phase2a-v1.1/manifest.json")
AUTH = "/rool-drive/CASS-Pipeline-Authorizations/eligibility_authorization.json"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def build(dest):
    if os.path.isdir(dest):
        shutil.rmtree(dest)
    os.makedirs(dest)
    man = {"version": "1.0", "bundle_id": os.path.basename(dest.rstrip("/")),
           "created_utc": "2026-12-31T22:30:00Z", "source_snapshot": os.path.relpath(SNAP_MANIFEST, STORE),
           "files": {}, "collections": {}, "entries": []}

    def add(relpath, digest, source):
        p = os.path.join(STORE, "objects", digest[:2], digest)
        if not os.path.isfile(p):
            raise SystemExit("missing object %s for %s" % (digest, relpath))
        b = open(p, "rb").read()
        if sha(b) != digest:
            raise SystemExit("object digest mismatch %s" % digest)
        out = os.path.join(dest, relpath)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, "wb").write(b)
        man["files"][relpath] = {"sha256": digest, "bytes": len(b), "source": source}
        man["entries"].append({"path": relpath, "sha256": digest, "bytes": len(b), "source": source})

    snap = json.load(open(SNAP_MANIFEST))
    for c, rec in sorted(snap["collections"].items()):
        rolled = hashlib.sha256()
        for member, d in sorted(rec["per_file_sha256"].items()):
            add("space/%s/%s" % (c, member), d, "2a-v1.1-snapshot")
            rolled.update(member.encode() + b"\0" + d.encode() + b"\n")
        man["collections"][c] = {"files": len(rec["per_file_sha256"]), "rolled_sha256": rolled.hexdigest(),
                                 "matches_snapshot": rolled.hexdigest() == rec["rolled_sha256"]}

    cov = json.load(open(os.path.join(HERE, "input_coverage_v2.json")))
    for c in cov["caches"]:
        add("repo/" + c["file"], c["sha256"], "repo-cache")
    for name, rec in sorted(cov["config"].items()):
        if name == "eligibility_authorization.json":
            b = open(AUTH, "rb").read()
            S.put(STORE, sha(b), b)
            add("config/" + name, sha(b), "authorization-record")
        else:
            live = os.path.join(REPO, name)
            b = open(live, "rb").read()
            assert sha(b) == rec["sha256"], name
            S.put(STORE, rec["sha256"], b)
            add("config/" + name, rec["sha256"], "repo-config")
    for p, rec in cov["external"].items():
        add("external/" + os.path.basename(p), rec["sha256"], "external")

    body = {k: man[k] for k in ("files", "collections")}
    man["bundle_digest"] = sha(json.dumps(body, sort_keys=True).encode())
    man["counts"] = {"files": len(man["files"]), "collections": len(man["collections"]),
                     "caches": len(cov["caches"]), "config": len(cov["config"]),
                     "external": len(cov["external"])}
    json.dump(man, open(os.path.join(dest, "bundle_manifest.json"), "w"), indent=1, sort_keys=True)
    return man


def verify(src):
    man = json.load(open(os.path.join(src, "bundle_manifest.json")))
    bad, ok = [], 0
    for rel, rec in man["files"].items():
        p = os.path.join(src, rel)
        if not os.path.isfile(p):
            bad.append({"path": rel, "problem": "missing"}); continue
        b = open(p, "rb").read()
        if sha(b) != rec["sha256"] or len(b) != rec["bytes"]:
            bad.append({"path": rel, "problem": "digest-or-size"}); continue
        ok += 1
    extra = [os.path.relpath(os.path.join(dp, f), src) for dp, dn, fn in os.walk(src) for f in fn
             if os.path.relpath(os.path.join(dp, f), src) not in man["files"]
             and f != "bundle_manifest.json"]
    body = {k: man[k] for k in ("files", "collections")}
    dg = sha(json.dumps(body, sort_keys=True).encode())
    return {"ok": not bad and not extra and dg == man["bundle_digest"], "files_ok": ok,
            "files_expected": len(man["files"]), "problems": bad[:20], "unexpected_files": extra[:20],
            "bundle_digest_matches": dg == man["bundle_digest"], "bundle_digest": dg}


def restore(src, dest):
    if os.path.isdir(dest):
        shutil.rmtree(dest)
    shutil.copytree(src, dest)
    return verify(dest)


def main():
    a = sys.argv[1:]
    if "--build" in a:
        d = a[a.index("--build") + 1]
        m = build(d)
        print(json.dumps(m["counts"], indent=1), m["bundle_digest"], m["collections"] and all(
            v["matches_snapshot"] for v in m["collections"].values()))
    elif "--verify" in a:
        print(json.dumps(verify(a[a.index("--verify") + 1]), indent=1))
    elif "--restore" in a:
        print(json.dumps(restore(a[a.index("--restore") + 1], a[a.index("--to") + 1]), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

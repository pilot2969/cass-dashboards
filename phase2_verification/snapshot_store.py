#!/usr/bin/env python3
"""CASS-PIPE-001 Phase 2A — content-addressed immutable input capture.

Takes a snapshot of every scientific input the builders read, stores each input file's
bytes once under objects/sha256/<aa>/<digest>, and writes a manifest that records:

  - collection membership: the exact set of file names per collection (add/remove visible)
  - content integrity:    sha256 per file and a rolled collection digest
  - external inputs:      files outside /space and the repo (e.g. portwatch csv)
  - caches:               repo cache files and absent caches named by scripts
  - network responses:    raw bodies if a bounded capture succeeds; otherwise recorded
                          as NOT CAPTURED (never fabricated)
  - effective config:     the eligibility exclusion list and the gate's pinned digest

Same-size and mtime-preserving mutations change the digest; membership changes change
the member list. Verification never reads mtime as evidence of content (R04).

usage:
  snapshot_store.py --store DIR [--space /space]            take a snapshot
  snapshot_store.py --verify MANIFEST [--space /space]      verify a snapshot
  snapshot_store.py --store DIR --label NAME                label the run dir
"""
import json, hashlib, os, sys, collections, datetime

def arg(n, d=None):
    for a in sys.argv[1:]:
        if a.startswith("--" + n + "="): return a.split("=", 1)[1]
    for i, a in enumerate(sys.argv[1:]):
        if a == "--" + n: return sys.argv[i + 2] if i + 2 < len(sys.argv) else True
    return d

def sha(b): return hashlib.sha256(b).hexdigest()

COLLECTIONS = ["journal", "mget_ledger", "absorption", "prediction", "repression_event",
               "legitimation_event",
               # read through dynamic path constants (Phase 1B inventory v2):
               "relief_capacity", "turning_pressure"]

def walk(root):
    """sorted relative paths of every regular file under root, dotfiles excluded"""
    out = []
    for dp, dn, fn in os.walk(root):
        dn[:] = sorted(d for d in dn if not d.startswith("."))
        for f in sorted(fn):
            if f.startswith("."): continue
            p = os.path.join(dp, f)
            out.append((os.path.relpath(p, root), p))
    return out

def capture_collection(store, root):
    members, digests, rolled = [], {}, hashlib.sha256()
    for rel, p in walk(root):
        b = open(p, "rb").read()
        d = sha(b)
        members.append(rel); digests[rel] = d
        rolled.update(rel.encode() + b"\0" + d.encode() + b"\n")
        put(store, d, b)
    return {"files": len(members), "members": members, "per_file_sha256": digests,
            "rolled_sha256": rolled.hexdigest()}

def put(store, d, b):
    p = os.path.join(store, "objects", d[:2], d)
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = p + ".tmp%d" % os.getpid()
        open(tmp, "wb").write(b); os.replace(tmp, p)

def capture_external(store, paths):
    out = {}
    for p in paths:
        if os.path.isfile(p):
            b = open(p, "rb").read(); d = sha(b); put(store, d, b)
            out[p] = {"present": True, "bytes": len(b), "sha256": d}
        else:
            out[p] = {"present": False, "bytes": None, "sha256": None}
    return out

def capture_caches(repo, store=None):
    out = {}
    for rel, p in walk(repo):
        if "cache" in rel.lower() and rel.endswith(".json"):
            b = open(p, "rb").read()
            if store: put(store, sha(b), b)
            out[rel] = {"bytes": len(b), "sha256": sha(b)}
    return out

NETWORK = [("FRED", "https://api.stlouisfed.org/"), ("Census ACS", "https://api.census.gov/"),
           ("NCES", "https://nces.ed.gov/")]

def capture_network(timeout=8, store=None):
    """bounded, read-only GET of the named base URLs; body stored if served.
    A failure is recorded as NOT CAPTURED — never substituted."""
    import urllib.request
    out = {}
    for name, url in NETWORK:
        rec = {"url": url, "captured": False, "bytes": None, "sha256": None, "note": None}
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "cass-pipeline-snapshot/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read(2_000_000)
                if store: put(store, sha(body), body)
                rec.update({"captured": True, "bytes": len(body), "sha256": sha(body),
                            "http_status": r.status})
        except Exception as e:
            rec["note"] = "NOT CAPTURED: %s: %s" % (type(e).__name__, str(e)[:160])
        out[name] = rec
    return out

def effective_config(repo):
    p = os.path.join(repo, "eligibility_exclusions.json")
    if not os.path.isfile(p): return {"eligibility_exclusions": {"present": False}}
    e = json.load(open(p))
    canon = json.dumps(sorted(e.get("exclusions", [])), ensure_ascii=False, separators=(",", ":"))
    return {"eligibility_exclusions": {"present": True, "path": "eligibility_exclusions.json",
            "exclusions_count": len(e.get("exclusions", [])),
            "declared_digest": e.get("exclusions_digest_sha256"),
            "recomputed_digest": sha(canon.encode()),
            "digest_matches": e.get("exclusions_digest_sha256") == sha(canon.encode())}}

def take(store, space, repo, label):
    stamp = datetime.datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    runs = os.path.join(store, "runs", stamp + (("-" + label) if label and label is not True else ""))
    os.makedirs(runs, exist_ok=True)
    man = {"version": "1.0", "captured_utc": stamp, "space_root": space,
           "collections": {}, "external": {}, "caches": {}, "network": {},
           "effective_config": effective_config(repo),
           "object_store": os.path.join(store, "objects"),
           "limitations": [
             "Network responses captured only where the base URL answered a bounded GET; "
             "a failure is recorded NOT CAPTURED, never substituted.",
             "The snapshot covers the six collections read through literal paths plus two "
             "collections read through dynamic path constants (relief_capacity, "
             "turning_pressure). The remaining dynamic-path inputs named by Phase 1B "
             "inventory v2 are NOT captured here.",
             "Historical reconstruction remains unestablished (P0-F3)."]}
    for c in COLLECTIONS:
        root = os.path.join(space, c)
        if os.path.isdir(root):
            man["collections"][c] = capture_collection(store, root)
        else:
            man["collections"][c] = {"files": 0, "members": [], "per_file_sha256": {},
                                     "rolled_sha256": None, "absent": True}
    man["external"] = capture_external(store, ["/rool-drive/data/chokepoints/portwatch_chokepoints.csv"])
    man["caches"] = capture_caches(repo, store)
    man["network"] = capture_network(store=store)
    json.dump(man, open(os.path.join(runs, "manifest.json"), "w"), indent=1, sort_keys=True)
    open(os.path.join(runs, "MANIFEST.sha256"), "w").write(sha(open(os.path.join(runs, "manifest.json"), "rb").read()) + "  manifest.json\n")
    return runs, man

def verify_store(manifest_path, store):
    """Check the object store against the manifest: every recorded digest must exist as an
    object whose bytes hash back to that digest. Independent of the live /space tree."""
    man = json.load(open(manifest_path))
    obj = os.path.join(store, "objects")
    digs = collections.OrderedDict()
    for c, rec in man["collections"].items():
        for rel, d in rec.get("per_file_sha256", {}).items():
            digs.setdefault(d, c + "/" + rel)
    for p, rec in man.get("external", {}).items():
        if rec.get("sha256"): digs.setdefault(rec["sha256"], p)
    for rel, rec in (man.get("caches") or {}).items():
        if isinstance(rec, dict) and rec.get("sha256"): digs.setdefault(rec["sha256"], "cache:" + rel)
    for n, rec in man.get("network", {}).items():
        if rec.get("sha256"): digs.setdefault(rec["sha256"], "network:" + n)
    missing, corrupt, ok = [], [], 0
    for d, src in digs.items():
        q = os.path.join(obj, d[:2], d)
        if not os.path.isfile(q): missing.append({"digest": d, "source": src}); continue
        b = open(q, "rb").read()
        if sha(b) != d or (os.path.getsize(q) != len(b)): corrupt.append({"digest": d, "source": src}); continue
        ok += 1
    return {"manifest": manifest_path, "store": obj, "distinct_objects": len(digs),
            "ok_objects": ok, "missing": missing, "corrupt": corrupt,
            "ok": not missing and not corrupt,
            "bytes_unique": sum(os.path.getsize(os.path.join(obj, d[:2], d)) for d in digs
                                if os.path.isfile(os.path.join(obj, d[:2], d)))}


def verify(manifest_path, space):
    man = json.load(open(manifest_path))
    out = {"manifest": manifest_path, "findings": [], "ok": True}
    for c, rec in man["collections"].items():
        root = os.path.join(space, c)
        if rec.get("absent"):
            out["findings"].append({"collection": c, "check": "presence", "result": "absent at capture"}); continue
        now = {rel: sha(open(p, "rb").read()) for rel, p in walk(root)}
        old = rec["per_file_sha256"]
        added = sorted(set(now) - set(old)); removed = sorted(set(old) - set(now))
        changed = sorted(k for k in set(now) & set(old) if now[k] != old[k])
        if added or removed or changed:
            out["ok"] = False
            out["findings"].append({"collection": c, "check": "membership_and_content",
                                    "added": added, "removed": removed, "changed": changed})
    return out

def main():
    store, space, repo = arg("store"), arg("space", "/space"), arg("repo", os.getcwd())
    if arg("verify-store"):
        r = verify_store(arg("verify-store"), store); print(json.dumps(r, indent=1)[:4000]); return 0 if r["ok"] else 1
    if arg("verify"):
        r = verify(arg("verify"), space)
        print(json.dumps(r, indent=1)); return 0 if r["ok"] else 1
    runs, man = take(store, space, repo, arg("label"))
    print(json.dumps({"run": runs, "collections": {k: v["files"] for k, v in man["collections"].items()},
                      "network_captured": sum(1 for v in man["network"].values() if v["captured"]),
                      "caches": len(man["caches"])}, indent=1))
    return 0

if __name__ == "__main__":
    sys.exit(main())

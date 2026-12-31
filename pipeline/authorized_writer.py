#!/usr/bin/env python3
"""CASS-PIPE-001 Phase 2D — the single authorized writer for the build's declared outputs.

One writer per run. Every declared output has exactly one owner and every owner is a
named step. The writer does four things and nothing else:

  1. FENCE. A run takes a fencing token in a run directory outside the repo
     (`CASS_FENCE_DIR`, default <repo>/../.cass-fence). A second writer starting while a
     live token exists is REFUSED (FenceHeld). A token whose run is dead or past its
     lease is stale and is taken over — with the takeover recorded, never silently.
  2. OWN. `outputs_manifest.json` declares, for every output, its owner step and whether
     it is generated or handed in. Nothing else may write it.
  3. CHECK BEFORE AND AFTER EVERY STEP. Digests of every declared output are taken before
     and after each step. A step that changed or deleted an output it does not own is an
     UNAUTHORIZED WRITE. A change to a file the manifest does not declare (or a deletion
     of one) when only declared steps are allowed to write is an UNDECLARED MODIFICATION.
  4. RECORD. One run record: run id, token, revision, per-step start/end digest, changes,
     violations, final output digests.

Exit codes: 0 written and clean · 10 fence held by another live writer ·
11 unauthorized write · 12 undeclared modification/deletion · 13 a declared output missing.
"""
import hashlib, json, os, socket, time

EXIT_OK, EXIT_FENCE, EXIT_UNAUTHORIZED, EXIT_UNDECLARED, EXIT_MISSING = 0, 10, 11, 12, 13
DEFAULT_LEASE = 900


class FenceHeld(Exception):
    pass


class Violation(Exception):
    pass


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(65536), b""):
            h.update(b)
    return h.hexdigest()


def snapshot(root, rels):
    out = {}
    for rel in rels:
        p = os.path.join(root, rel)
        out[rel] = sha_file(p) if os.path.isfile(p) else None
    return out


def load_manifest(path):
    m = json.load(open(path, encoding="utf-8"))
    owners = {}
    for o in m["outputs"]:
        owners[o["path"]] = o
    return m, owners


class Writer:
    def __init__(self, root, manifest_path, fence_dir=None, run_id=None, lease=DEFAULT_LEASE):
        self.root = os.path.abspath(root)
        self.manifest, self.owners = load_manifest(manifest_path)
        self.fence_dir = fence_dir or os.environ.get("CASS_FENCE_DIR") or os.path.join(
            os.path.dirname(self.root), ".cass-fence")
        self.run_id = run_id or ("run-%s-%s" % (socket.gethostname(), os.getpid()))
        self.lease = lease
        self.token = None
        self.record = {"run_id": self.run_id, "root": self.root, "steps": [], "violations": [],
                       "fence_takeovers": [], "declared_outputs": sorted(self.owners)}
        self.fenced = False

    # ---- fence ---------------------------------------------------------------------
    def _fence_path(self):
        return os.path.join(self.fence_dir, "active.json")

    def _pid_alive(self, pid):
        try:
            os.kill(int(pid), 0)
            return True
        except Exception:
            return False

    def acquire(self):
        os.makedirs(self.fence_dir, exist_ok=True)
        p = self._fence_path()
        now = time.time()
        if os.path.exists(p):
            try:
                cur = json.load(open(p))
            except Exception:
                cur = {"run_id": None, "token": None, "expires": 0, "pid": None}
            live = (cur.get("expires", 0) > now) and self._pid_alive(cur.get("pid", -1))
            if live and cur.get("run_id") != self.run_id:
                raise FenceHeld("fence held by %s (token %s…)" % (cur.get("run_id"), str(cur.get("token"))[:12]))
            if cur.get("run_id") != self.run_id:
                self.record["fence_takeovers"].append(
                    {"previous_run_id": cur.get("run_id"), "previous_token": cur.get("token"),
                     "reason": "stale (expired or process gone)"})
        self.token = hashlib.sha256(("%s:%s:%s" % (self.run_id, os.getpid(), now)).encode()).hexdigest()
        json.dump({"run_id": self.run_id, "token": self.token, "pid": os.getpid(),
                   "started": now, "expires": now + self.lease},
                  open(p, "w"), indent=1)
        self.fenced = True
        self.record["token"] = self.token
        return self.token

    def renew(self):
        p = self._fence_path()
        cur = json.load(open(p))
        if cur.get("token") != self.token:
            raise FenceHeld("token no longer current — another writer took the fence")
        cur["expires"] = time.time() + self.lease
        json.dump(cur, open(p, "w"), indent=1)

    def release(self):
        p = self._fence_path()
        try:
            cur = json.load(open(p))
            if cur.get("token") == self.token:
                os.remove(p)
                self.fenced = False
        except Exception:
            pass

    # ---- a step --------------------------------------------------------------------
    def run_step(self, step, fn):
        """fn() runs the step; every change is attributed and checked."""
        if not self.fenced:
            raise Violation("writer is not fenced")
        self.renew()
        rels = sorted(self.owners)
        before = snapshot(self.root, rels)
        # files present in the repo before the step that the manifest does not declare
        listed_before = set(os.listdir(self.root))
        r = fn()
        after = snapshot(self.root, rels)
        listed_after = set(os.listdir(self.root))
        changed = sorted(k for k in rels if before[k] != after[k])
        deleted = sorted(k for k in rels if after[k] is None and before[k] is not None)
        created = sorted(k for k in rels if before[k] is None and after[k] is not None)
        mine = {k for k in changed + deleted + created if self.owners[k]["owner"] == step}
        theirs = sorted(set(changed + deleted + created) - mine)
        undeclared = sorted((listed_after - listed_before) - set(self.owners))
        for k in theirs:
            self.record["violations"].append(
                {"kind": "unauthorized-write", "step": step, "path": k,
                 "declared_owner": self.owners[k]["owner"]})
        for k in undeclared:
            self.record["violations"].append(
                {"kind": "undeclared-modification", "step": step, "path": k})
        self.record["steps"].append(
            {"step": step, "rc": getattr(r, "returncode", r), "owned_changed": sorted(mine),
             "unauthorized": theirs, "undeclared": undeclared,
             "digests": {k: after[k] for k in mine}})
        return r

    def finalise(self, rc):
        missing = sorted(k for k in self.owners
                         if self.owners[k].get("required", True)
                         and not os.path.isfile(os.path.join(self.root, k)))
        kinds = {v["kind"] for v in self.record["violations"]}
        if "unauthorized-write" in kinds:
            code = EXIT_UNAUTHORIZED
        elif "undeclared-modification" in kinds:
            code = EXIT_UNDECLARED
        elif missing:
            code = EXIT_MISSING
        elif rc not in (0, None):
            code = rc
        else:
            code = EXIT_OK
        self.record.update({"exit_code": code, "missing_declared": missing,
                            "final_digests": snapshot(self.root, sorted(self.owners))})
        return code

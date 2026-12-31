#!/usr/bin/env python3
"""CASS-PIPE-001 Phase 2E (prerequisites R01/R02) — the single authorized writer.

One writer per run, fencing token in a run directory outside the repo.

  1. FENCE, ACQUIRED ATOMICALLY. `acquire()` takes an exclusive lock file
     (`acquire.lock`, O_CREAT|O_EXCL), reads the current fence record, refuses if it is
     held by another live writer (FenceHeld), otherwise raises the epoch and installs its
     own token by atomic replace of `active.json`. Two writers racing therefore cannot
     both win: acquisition is serialised by the lock and the token is a compare-and-swap
     value, not a timestamp guess.
  2. STAGED BUILD, TOKEN CHECKED AT COMMIT. Steps run in a STAGING copy of the repo, not
     in it. Every step's outputs are committed to the repo only while holding
     `commit.lock` and only after re-reading the fence: if the token is no longer this
     writer's, NOTHING IS COMMITTED and the run ends TOKEN LOST (exit 14). A writer whose
     lease expired and was superseded can therefore never overwrite its successor's
     output. `release()` also only removes the fence if the token is still its own.
  3. RECURSIVE RECONCILIATION OF THE GOVERNED POPULATION (R01). After every step the whole
     staged tree is walked and compared, path by path, against the walk before it —
     not just the top-level directory listing. Any file created at any depth, any existing
     undeclared file modified, and any existing undeclared file deleted is recorded as an
     undeclared modification. A declared output changed by a step that does not own it is
     an unauthorized write.
  4. RECORD. run id, token, epoch, revision, per-step digests, changes, violations, the
     commit decision for every step, final digests of every declared output.

Exit codes: 0 written and clean · 10 fence held by another live writer ·
11 unauthorized write · 12 undeclared modification/deletion · 13 a declared output missing ·
14 token lost (superseded at commit — nothing committed).
"""
import hashlib, json, os, shutil, socket, sys, time

EXIT_OK, EXIT_FENCE, EXIT_UNAUTHORIZED, EXIT_UNDECLARED, EXIT_MISSING, EXIT_TOKEN_LOST = 0, 10, 11, 12, 13, 14
DEFAULT_LEASE = 900
LOCK_STALE_AFTER = 120.0
IGNORED = (".git",)


class FenceHeld(Exception):
    pass


class TokenLost(Exception):
    pass


class Violation(Exception):
    pass


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(65536), b""):
            h.update(b)
    return h.hexdigest()


def tree_snapshot(root):
    """Every file under root (recursively, .git excluded) -> sha256. R01."""
    out = {}
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in IGNORED]
        for f in fn:
            p = os.path.join(dp, f)
            out[os.path.relpath(p, root)] = sha_file(p)
    return out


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


def _read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _atomic_write(path, data):
    tmp = path + ".tmp.%d" % os.getpid()
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


class Writer:
    def __init__(self, root, manifest_path, fence_dir=None, run_id=None, lease=DEFAULT_LEASE,
                 staging=True):
        self.root = os.path.abspath(root)
        self.manifest, self.owners = load_manifest(manifest_path)
        self.fence_dir = fence_dir or os.environ.get("CASS_FENCE_DIR") or os.path.join(
            os.path.dirname(self.root), ".cass-fence")
        self.run_id = run_id or ("run-%s-%s" % (socket.gethostname(), os.getpid()))
        self.lease = lease
        self.staging_enabled = staging
        self.token = None
        self.epoch = None
        self.staged = None      # staging root, when staging is on
        self.work = self.root   # where steps write
        self.lost = False
        self.record = {"run_id": self.run_id, "root": self.root, "steps": [], "violations": [],
                       "fence_takeovers": [], "declared_outputs": sorted(self.owners),
                       "governed_population_root": None, "exit_code": None}
        self.fenced = False

    # ---- locks ---------------------------------------------------------------------
    def _lock_path(self, name):
        return os.path.join(self.fence_dir, name)

    class _Lock:
        def __init__(self, path):
            self.path = path
            self.fd = None

        def __enter__(self):
            deadline = time.time() + 30
            while True:
                try:
                    self.fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                    os.write(self.fd, json.dumps({"pid": os.getpid(), "t": time.time()}).encode())
                    return self
                except FileExistsError:
                    try:
                        st = os.stat(self.path)
                        if time.time() - st.st_mtime > LOCK_STALE_AFTER:
                            os.remove(self.path)
                            continue
                    except FileNotFoundError:
                        continue
                    if time.time() > deadline:
                        raise FenceHeld("lock %s held" % os.path.basename(self.path))
                    time.sleep(0.02)

        def __exit__(self, *a):
            try:
                os.close(self.fd)
            finally:
                try:
                    os.remove(self.path)
                except FileNotFoundError:
                    pass

    # ---- fence ---------------------------------------------------------------------
    def _fence_path(self):
        return os.path.join(self.fence_dir, "active.json")

    def _pid_alive(self, pid):
        try:
            os.kill(int(pid), 0)
            return True
        except Exception:
            return False

    def _live(self, cur, now=None):
        now = time.time() if now is None else now
        return bool(cur) and cur.get("expires", 0) > now and self._pid_alive(cur.get("pid", -1))

    def acquire(self):
        os.makedirs(self.fence_dir, exist_ok=True)
        p = self._fence_path()
        now = time.time()
        with self._Lock(self._lock_path("acquire.lock")):
            cur = _read_json(p, {}) or {}
            if cur and cur.get("run_id") != self.run_id and self._live(cur, now):
                raise FenceHeld("fence held by %s (token %s…)" % (cur.get("run_id"), str(cur.get("token"))[:12]))
            if cur and cur.get("run_id") != self.run_id:
                self.record["fence_takeovers"].append(
                    {"previous_run_id": cur.get("run_id"), "previous_token": cur.get("token"),
                     "previous_epoch": cur.get("epoch"), "new_epoch": int(cur.get("epoch", 0)) + 1,
                     "reason": "stale (expired or process gone)"})
            self.epoch = int(cur.get("epoch", 0)) + 1
            self.token = hashlib.sha256(
                ("%s:%d:%s:%s" % (self.run_id, self.epoch, os.getpid(), os.urandom(8).hex())).encode()).hexdigest()
            _atomic_write(p, json.dumps(
                {"run_id": self.run_id, "token": self.token, "epoch": self.epoch, "pid": os.getpid(),
                 "started": now, "expires": now + self.lease}, indent=1).encode())
        self.fenced = True
        self.record["token"] = self.token
        self.record["epoch"] = self.epoch
        if self.staging_enabled:
            base = os.path.join(os.path.dirname(self.fence_dir), ".cass-staging")
            self.staged = os.path.join(base, "run-%d-%d" % (os.getpid(), int(now * 1000)))
            shutil.rmtree(self.staged, ignore_errors=True)
            os.makedirs(os.path.dirname(self.staged), exist_ok=True)
            shutil.copytree(self.root, self.staged, ignore=shutil.ignore_patterns(*IGNORED), symlinks=True)
            self.work = self.staged
            self.record["governed_population_root"] = "staging copy of repo (steps never write the repo directly)"
        else:
            self.record["governed_population_root"] = "repo (staging disabled — test fixtures only)"
        return self.token

    def current_fence(self):
        return _read_json(self._fence_path(), {}) or {}

    def token_is_current(self):
        return self.fenced and self.current_fence().get("token") == self.token

    def renew(self):
        """Extend the lease — only while the token is still ours, under the commit lock."""
        with self._Lock(self._lock_path("commit.lock")):
            cur = self.current_fence()
            if cur.get("token") != self.token:
                self.lost = True
                raise TokenLost("token no longer current — superseded by %s (epoch %s)" %
                                (cur.get("run_id"), cur.get("epoch")))
            cur["expires"] = time.time() + self.lease
            _atomic_write(self._fence_path(), json.dumps(cur, indent=1).encode())

    def release(self):
        p = self._fence_path()
        try:
            with self._Lock(self._lock_path("commit.lock")):
                cur = self.current_fence()
                if cur.get("token") == self.token:
                    os.remove(p)
                    self.fenced = False
        except Exception:
            pass
        if self.staged:
            shutil.rmtree(self.staged, ignore_errors=True)

    # ---- commit --------------------------------------------------------------------
    def commit(self, step, pairs):
        """Write the step's owned outputs from staging to the repo — ONLY if the token is
        still ours, checked under the commit lock (R02)."""
        if not pairs:
            return {"committed": [], "token_valid_at_commit": self.token_is_current()}
        with self._Lock(self._lock_path("commit.lock")):
            cur = self.current_fence()
            if cur.get("token") != self.token:
                self.lost = True
                self.record["violations"].append(
                    {"kind": "token-lost", "step": step,
                     "superseded_by": cur.get("run_id"), "superseded_epoch": cur.get("epoch")})
                return {"committed": [], "token_valid_at_commit": False,
                        "refused": "token superseded by %s" % cur.get("run_id")}
            cur["expires"] = time.time() + self.lease
            _atomic_write(self._fence_path(), json.dumps(cur, indent=1).encode())
            done = []
            for rel in pairs:
                src = os.path.join(self.work, rel)
                dst = os.path.join(self.root, rel)
                if os.path.isfile(src):
                    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
                    _atomic_write(dst, open(src, "rb").read())
                    done.append(rel)
                elif os.path.isfile(dst):
                    os.remove(dst)
                    done.append(rel + " (deleted)")
            return {"committed": sorted(done), "token_valid_at_commit": True}

    # ---- a step --------------------------------------------------------------------
    def run_step(self, step, fn):
        """fn() runs the step in the staging tree; the whole staged tree is reconciled."""
        if not self.fenced:
            raise Violation("writer is not fenced")
        if self.lost or not self.token_is_current():
            self.lost = True
            raise TokenLost("token lost before step %s" % step)
        before = tree_snapshot(self.work)
        r = fn()
        after = tree_snapshot(self.work)
        created = sorted(k for k in after if k not in before)
        deleted = sorted(k for k in before if k not in after)
        modified = sorted(k for k in after if k in before and after[k] != before[k])
        touched = created + modified + deleted
        mine, theirs, undeclared = [], [], []
        for k in sorted(set(touched)):
            owner = self.owners.get(k)
            if owner is None:
                undeclared.append({"path": k, "change": "created" if k in created else
                                   ("deleted" if k in deleted else "modified"),
                                   "nested": "/" in k})
            elif owner["owner"] == step:
                mine.append(k)
            else:
                theirs.append(k)
        for k in theirs:
            self.record["violations"].append(
                {"kind": "unauthorized-write", "step": step, "path": k,
                 "declared_owner": self.owners[k]["owner"]})
        for u in undeclared:
            self.record["violations"].append(
                {"kind": "undeclared-modification", "step": step, "path": u["path"],
                 "change": u["change"], "nested": u["nested"]})
        cinfo = self.commit(step, mine) if self.staged else {"committed": sorted(mine),
                                                             "token_valid_at_commit": self.token_is_current()}
        self.record["steps"].append(
            {"step": step, "rc": getattr(r, "returncode", r), "owned_changed": sorted(mine),
             "unauthorized": theirs, "undeclared": undeclared,
             "commit": cinfo,
             "digests": snapshot(self.work, mine)})
        return r

    def finalise(self, rc):
        missing = sorted(k for k in self.owners
                         if self.owners[k].get("required", True)
                         and not os.path.isfile(os.path.join(self.root, k)))
        kinds = {v["kind"] for v in self.record["violations"]}
        if self.lost or "token-lost" in kinds:
            code = EXIT_TOKEN_LOST
        elif "unauthorized-write" in kinds:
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
                            "final_digests": snapshot(self.root, sorted(self.owners)),
                            "token_valid_at_finalise": self.token_is_current()})
        return code

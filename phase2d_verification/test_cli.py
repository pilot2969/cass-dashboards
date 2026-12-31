#!/usr/bin/env python3
"""P2D prerequisite P02 — failure propagation through the REAL command entry point.

Runs `python3 replay3.py run ...` as a subprocess (not the run_once function) on:

  A. the pinned bundle                      -> the operational build passes -> process exit 0
  B. a gate-failing fixture (its own pin)   -> the gate FAILs           -> process exit 7

The fixture is a copy of the bundle with one prediction card's resolution altered — the
gate's record.reconcile assertion must reject it — re-sealed and pinned by ITS OWN digest — the same device as the sensitvity mode, an experiment on a labelled input.
"""
import json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPLAY = os.path.join(HERE, "replay3.py")
BUNDLE = "/rool-drive/CASS-Pipeline-InputBundles/20261231T-2d-v1"
PIN = "ff97198bee4503f3ee65877ed50b425c35843ab61974e3c192daf38c7dd709a5"
sys.path.insert(0, HERE)
import input_bundle as IB
import hashlib


def sha(b):
    return hashlib.sha256(b).hexdigest()


def seal(mut):
    mp = os.path.join(mut, "bundle_manifest.json")
    mm = json.load(open(mp))
    for rel, rec in mm["files"].items():
        p = os.path.join(mut, rel)
        b = open(p, "rb").read()
        rec["sha256"] = sha(b); rec["bytes"] = len(b)
    for e in mm["entries"]:
        b = open(os.path.join(mut, e["path"]), "rb").read()
        e["sha256"] = sha(b); e["bytes"] = len(b)
    body = {k: mm[k] for k in ("files", "collections")}
    mm["bundle_digest"] = sha(json.dumps(body, sort_keys=True).encode())
    json.dump(mm, open(mp, "w"), indent=1, sort_keys=True)
    return IB.verify(mut)["bundle_digest"]


def run(args):
    p = subprocess.run([sys.executable, REPLAY, "run"] + args, capture_output=True, text=True, timeout=1800)
    return p.returncode, (p.stdout or "")[-1500:], (p.stderr or "")[-500:]


def main():
    out = {}
    tmp = "/tmp/cass-2d-cli-fixture"
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(BUNDLE, tmp)
    card = os.path.join(tmp, "space/prediction/2026-11-03-house-democratic-control.json")
    j = json.load(open(card)); j["resolution"] = "HIT"; json.dump(j, open(card, "w"), indent=1)
    pin_b = seal(tmp)
    out["fixture_pin"] = pin_b
    out["fixture_is_not_production"] = pin_b != PIN

    rc_bad, so_bad, se_bad = run(["--bundle=" + tmp, "--pin=" + pin_b, "--tag=fixture-gate-fail"])
    out["gate_failing_fixture"] = {"process_exit_code": rc_bad, "stderr_tail": se_bad}
    rc_ok, so_ok, se_ok = run([])
    out["pinned_bundle"] = {"process_exit_code": rc_ok, "stderr_tail": se_ok}
    out["as_expected"] = (rc_bad == 7 and rc_ok == 0)
    out["exit_code"] = 0 if out["as_expected"] else 1
    json.dump(out, open(os.path.join(HERE, "test_cli.json"), "w"), indent=1)
    print(json.dumps(out, indent=1)[:800])
    return out["exit_code"]


if __name__ == "__main__":
    sys.exit(main())

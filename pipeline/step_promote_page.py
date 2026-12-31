#!/usr/bin/env python3
"""CASS-PIPE-001 Phase 2D — step: promote the reviewable page to the live page.

Extracted VERBATIM from the inline `python3 - <<'PY2'` heredoc in sync_data.sh
(2026-12-31 Phase 2D inventory, step D-07). Behaviour is unchanged: staging furniture is
stripped from preview.html and the result is written to Internal Telemetry.html; if any
staging marker survives the scrub the step exits 1 and writes nothing.

This is a DERIVATION STEP, not a copy. It was replayed by no earlier phase, and its absence
from the Phase 2C replay is the whole of P2C-R10: Internal Telemetry.html was rebuilt by
build_register.py (which matched the record heading) and never re-derived from preview.html,
so the record panel the gate checks had been destroyed.
"""
import re,sys
src=open("preview.html",encoding="utf-8").read()
out=src
# staging bar: strip any .mockbar div regardless of attributes or inner tags
out=re.sub(r'<div class="mockbar"[^>]*>.*?</div>\s*','',out,flags=re.S)
out=re.sub(r'<title>.*?</title>','<title>CASS — Continuity and Absorption Signal Stack</title>',out,count=1)
# footer version: drop a -preview / -staging suffix wherever it appears on a .ftver span
out=re.sub(r'(<span class="ftver">)([^<]*?)-(?:preview|staging)(</span>)',r'\1\2\3',out)
# any generated/footer note that declares itself a staging or preview page. Phrase-level only:
# an earlier attempt replaced the whole <div>, which took the footer <span class="ftver">
# with it and broke docs.changelog. Never rewrite a container to fix a sentence.
out=out.replace('Preview page, staging only.','Live build.')
out=re.sub(r'[Ss]taging preview build\.','live build.',out)
out=out.replace('— staging preview build.','— live build.')
# 2026-11-12: the H1 and the data-layer stamp carried the staging identity in prose the
# phrase list never matched — the live board shipped reading "CASS — restructured board,
# live preview" with every gate green, because no check looked at the heading. Both are now
# wrap-marked .staging-tag spans and stripped here; a bare "live preview" in the h1 or
# "this page reads the same data.json the live board does" in the stamp is what shipped.
out=re.sub(r'<span class="staging-tag">.*?</span>','',out,flags=re.S)
# self-check: nothing on the promoted page may still announce itself as staging
marks=[]
if re.search(r'class="mockbar"',out): marks.append('staging bar')
if re.search(r'\(STAGING\)',out): marks.append('title STAGING')
if re.search(r'staging only|staging preview build',out,re.I): marks.append('staging note')
if re.search(r'<span class="ftver">[^<]*-(?:preview|staging)</span>',out): marks.append('footer -preview')
if re.search(r'class="staging-tag"',out): marks.append('staging-tag span')
_h1=re.search(r'<h1>(.*?)</h1>',out,re.S)
if _h1 and re.search(r'preview|staging',_h1.group(1),re.I): marks.append('h1 still says preview')
# the stamp check must be scoped to the code that sets the stamp: this page's own
# change log quotes the defect in prose, and a whole-page substring match fired on the
# description rather than on the thing described (2026-11-12, first attempt).
_stamplines=[l for l in out.splitlines() if '"stamp"' in l]
if any('reads the same data.json the live board does' in l for l in _stamplines): marks.append('stamp calls itself not-the-live-board')
if marks:
    print("PROMOTION ABORTED — staging furniture survived the scrub: "+", ".join(marks),file=sys.stderr)
    sys.exit(1)
open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "Internal Telemetry.html"),"w",encoding="utf-8").write(out)
print("promoted: preview.html -> Internal Telemetry.html (%d bytes, staging furniture: none)"%len(out))

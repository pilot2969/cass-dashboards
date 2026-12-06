# Dehumanization corpus review — 2026-12-05

Full sweep of `/space` for dehumanization material. Previous assumption ("we've at least tagged events") is correct, and understates it: the corpus is **three parallel ledgers that have never been reconciled**, one of which is a working timeseries, one a set of thematic notes, and one a vocabulary grep of the journal.

## 1. Inventory

| Ledger | Count | Shape | Status |
|---|---|---|---|
| `/space/absorption` (specimens) | 276 objects, **97** with `dehumanization_frame: true` | date, theme, flank, channel, reaction, aim | the only coded timeseries |
| tags containing "dehuman" across other collections | 34 objects | notes, observations, research programmes | unstructured, no shared schema |
| `/space/journal` vocabulary hits | 27 objects | term-matched (dehumaniz*, vermin, subhuman, parasite, bestial, infestation, cockroach) | read, not coded |
| `/space/prediction` cards | 1 live (`dehumanization-velocity-turning-signal`, P17-T, made 2026-09-16) + 2 adjacent | forecast | consumer of the absorption series |

Also on file: `protocol/dehumanization-specimen-capture` (2026-09-26, amended 2026-10-05), `note/journal-dehumanization-provenance-pass` (2026-11-06), `note/2026-11-06-flank-retro-code-audit`, `prediction/institutional-health-arbiter-refinement`, and the published `reviews/Dehumanization Index.md` (27 rows, oldest first).

## 2. The timeseries, as recorded

Frame-true specimens by month: 2025-08 **2**, 2025-09 **3**, then **nothing until 2026-09**, 2026-09 **10**, 2026-10 **57**, 2026-11 **22**, 2026-12 **3**.

The nine-month hole (Oct 2025 – Aug 2026) is an intake gap, not a world state. During it the same corpus was recording the drift — the journal carries dehumanization vocabulary from 2025-08-28 and densifies from May 2026. **Any slope computed across that hole measures the sampler.** The P17-T confirmer (Tier 2: monthly count of `dehumanization_frame: true` against a 90-day rolling baseline) cannot be adjudicated on this series until the hole is backfilled or the baseline is redefined as post-2026-08 only.

## 3. Composition (frame-true, n=97)

- **Flank: right 86 / mixed 6 / left 3 / structure 2.** The 2026-10-05 amendment required a deliberate left counterweight and required coding power position rather than partisanship. Nine weeks later the left stratum holds three objects.
- **Channel: direct 37 / national 34 / feed 17 / both 7 / desk 2.** Direct-channel (the operator's own posting) leads, which is the migration-up-hierarchy tell P17-T's Tier 1 watches for.
- **Power position** filled on 196 of 276 objects (71%); **direction** on 195. The amendment is partially executed, not enforced.

## 4. Five defects, in order of how much they damage the product

1. **The flag disagrees with the blind recode.** The 2026-11-06 stratified audit found ~65% of the then-224 objects carried a dehumanization frame (145 of 224); the boolean records 35% (96 of 275). One of the two is wrong at scale, and the boolean is what the forecast card counts.
2. **The capture protocol is essentially unexecuted.** It demands the post plus six comment frames sorted by relevance with full engagement metadata. `reaction` is `None` on 231 of 275 objects, `unknown` on 23, and carries real thread data on **two**. The approval-sorted telemetry the protocol exists to preserve does not exist. Every "engagement" claim built on this corpus is inference from the post alone.
3. **The left flank is not measurable.** Blind purity of the stored left label was 33% — four of six carried no frame at all. Any right/left ratio quoted from the corpus is a statement about the sampler.
4. **Label inflation.** Agreement with the blind recode was 68.3% exact, kappa 0.53. Thirteen of nineteen disagreements were stored-label cases where the blind read found no frame. The honest headline is not "92% right" but "overwhelmingly right, magnitude unknown, one third of the bin is not a specimen."
5. **Three ledgers, no join key.** An event can exist in absorption, in a tagged note and in the journal without a shared id. The 5 November Dearborn cluster alone has four note-side objects and one absorption record.

## 5. Today's specimen — process break, now closed

The Hegseth execution specimen was first filed to `/space/observation` only. The absorption bin is the series; anything filed outside it does not enter the count. Added to absorption as `2026-12-05-hegseth-firing-squad-dead-islamist` (institutional / right / direct / reaction unknown), with `source_ref` to the observation. Filed at `unknown` rather than a fabricated reaction value, because no thread frames were captured — consistent with defect 2, not an exception to it.

## 6. What survives

- Dehumanization is right-dominant in this corpus by a wide margin, after every correction. Magnitude is not established.
- The instrument is older than the codification: watching from 2025-08-28, coding from 2026-10-05. About thirteen months of dated pre-instrument observation, which is the corpus's real asset.
- The provenance negative finding from 2026-11-06 stands and should still govern public framing: the corpus supports "watched the drift for two years, then saw the frame arrive," not "tracked dehumanization for two years."

## 7. Recommended repairs (not yet done)

1. Re-derive `dehumanization_frame` from the blind-audit coding rule across all 276 objects rather than adding to a 35%-flagged series.
2. Define the velocity baseline as post-2026-08, or accept that the nine-month hole voids Tier 2 until backfilled.
3. Retire the left-right ratio from any published output until the left stratum is built by targeted capture rather than mirror sweeps.
4. Run the 6-frame capture on new specimens only — do not retro-fit old ones.
5. Give the three ledgers a join key before the next review.

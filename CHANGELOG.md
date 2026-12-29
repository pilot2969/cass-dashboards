# Changelog

### v5.8.1 — the Record tab now states the 20 November pacing rule
- **What was wrong.** The note under the record table read "a card that expires unresolved is a MISS by rule" — the pre-amendment rule. The owner ruling of 20 November 2026 makes an unresolved direction card a pacing data point, not a MISS; dates still bind where the date is the mechanism.
- **Change.** Text only in `preview.html` and `Internal Telemetry.html`. No dial, composite, leg input or score moved.
- **Left as written.** 13 `/space/prediction` cards carry `expiry_basis` strings written before the ruling. They are pre-amendment commitments and are flagged for the owner, not rewritten.

### v5.8.0 — 6.1 gains a second axis: wire-sweep pressure under the lane map (staging only, awaiting approval)
- **What was added.** A pressure strip on the same week grid as the lane map: weekly mean of the sum of the eight gauge shares (`share_pct`) from g4 wire sweeps, starting **10 Nov 2026** when g4 began — blank to the left of that date because no pressure reading exists. Days with several runs are averaged; a week is the mean of days present and is drawn hollow where fewer than 7 days exist.
- **Source.** `wire-pressure.json`, built by `/rool-drive/Tools/lane-pressure-overlay/build.py` from `/rool-drive/Master Thesis/Wire Sweeps/`.
- **Why.** The lane map measures *our writing*; the strip measures *story intake*. The divergence is the point: weeks of 30 Nov → 14 Dec read pressure 17.3, 18.6, 18.2 (the highest sustained readings since the sweeps began) while lane-map object count fell 77 → 46 → 12.
- **No reading moved.** No dial, no composite, no leg input. Lane chart, controls and data unchanged. PREVIEW tag stands.

### v5.7.0 — a longitudinal narrative map arrives on Tab 6 (preview), and the lane taxonomy is coded rather than typed
- **What it is.** Section 6.1, *Narrative lane map*, sits under the wire ledger on the Record tab: every dated object since 1 September — **1,680 objects across observation, absorption, mget_ledger, prediction, watch and journal, 16 weekly buckets** — assigned one primary lane of 24, drawn as a stacked streamgraph of **share of that week**, with a bar-chart race beneath that grows, shrinks and reorders as the animation runs. Share / raw count, play / pause, scrubber, isolate a lane by clicking it.
- **Share, not count.** Week size ranges 12–213 (×18); the panel prints that, and prints the real limit: this measures **our dated writing**, not the world and not the feed.
- **What is counted.** The six Facebook feed-session observations are in the corpus as **one object each** (their write-ups). Their per-post units are not in the map. Stage 3 — share of what was served — stays staged until N ≥ ~20 sessions.
- **Taxonomy is a file.** Lane regexes live in `/rool-drive/Tools/narrative-lane-map/lanes.json` (v1.0, 23 lanes + other), with the rule written out: most case-insensitive regex hits wins, ties to the earlier lane, no hit is *other*. `build_lanes.py` reads it and writes both preview JSON and `CASS Dashboard/lane-map.json`. Rebuild: 1,680 objects, 59 other (3.5%).
- **Version drift fixed.** Title and masthead said v5.4.0 while footer and change log said v5.6.0; all now read v5.7.0.
- **No reading moved.** M, G, E, T untouched; no dial, no composite, no leg input. Labelled PREVIEW: the taxonomy is a draft keyword pass.

### v5.4.0 — CASS gets its acronym back, the resemblance placeholder comes off, and T explains its own central actor
- **The header states the name.** The page has said *CASS* since it existed and never said what the letters were. They are **Corruption & Authoritarian Stability Score** — the expansion the first dashboard carried on 2026-09-11, and the only one anywhere in the corpus. A four-cell expansion now sits under the h1, each initial aligned with its word.
- **The resemblance placeholder is removed** from Tab 1. A placeholder that survives a rebuild stops being a work order and becomes furniture. The work it described (coding `/space/mget_control` as a table, ranking cases by legs agreeing) is unchanged and still undone; the board no longer promises it where a reader looks for results.
- **New on Tab 5: what the vanguard is, and how it drives the turning.** The board used the word in three panels and defined it in none. The panel gives the definition, the mechanism (the order is held up by that apparatus's compliance, so the turning is the moment it acts against the order it is inside), the four dated tests D1–D4, and the second variable — direction, read from *who the vanguard acted with*, never from how the episode ended.
- **All fourteen registered cases printed** with the act cited, the test that fired, the direction and whether the order survived: 7 of 14 fired, 0 of 7 controls false-alarmed, direction 5 replacement / 1 split / 1 restoration. The panel says in the same breath that the separation is a **specification, not a result** — the tests were drafted knowing the outcomes, there is no out-of-sample case, and a clean split on n=1 is a hypothesis. The kill condition is printed beside the counts.
- **A stale count corrected in the instrument register:** it read *direction 6 replacement / 1 restoration*; the collection says 5 / 1 / 1. The split value was added on 2026-11-06 and the register's line was never re-counted. Both the register object and the page now read from the cases.
- No reading moved. M 96.6, G 4.5, E 11.8, T 82 load with the vanguard absent.

### v5.3.0 — the handover panel stops saying "absent", and the rebuild found a gate that does not exist
- **The claim was narrower than the wording.** The panel printed the handover as *absent*. The docking test asks whether an alignment outside the state can dock into it; a patronage relationship never has to dock, because it is already inside and receiving continuously. "Absent" was reading the shape of the relationship, not the existence of a receiver — and it read as reassurance when the condition is the opposite. The claim is now **no independent receiver, reception unmediated**. The leg 4 reading is unchanged at 82 load; what changed is what that reading means.
- **Four states, not one.** Empty slot (attrition) · occupied-and-refused (fastest route to a break in the corpus) · no-slot-needed (absorption) · absorbed (no boundary left, so aim-direction stops being a variable). The fourth was added because 1934 was being cited as the case for state 3 and is not one — that patron eliminated the vanguard, which is consumption, not discharge. State 3's mechanism ships as an assumption awaiting a test.
- **The circularity is on the page.** Case assignments were made with outcomes known. They are labelled descriptions until re-derived blind; the text says the middle column is not evidence and must not be quoted as a base rate. The corpus has no case of state 2 in an intact order and none of state 3 — the scheme classifies a gap.
- **Three falsifiers, dated.** F1 aim-direction coded by 18 Dec (kills state 3, reverts to state 1's forecast) · F2 vanguard acts against the patron's coded interest (converts to state 2 — escalation, not relief) · F3 leg 4's kill condition, carried, testing the instrument under the claim. The test applied to each is printed: if the preferred reading survives both branches it is not a falsifier. F3 alone passes. **Registration = deadline:** if coding has not happened by 18 Dec the panel comes off the board and the missing coding is the result.
- **A gate that does not exist, removed.** The first build put a term end on 20 Jan 2027 with F2 resolving there. There is no inauguration then — `/space/gate_calendar/2027-01-20-inauguration` carried the 2024 sequence shifted two years and was marked *verified*, while the board's own wire copy said Inauguration Day 2029. Three objects (electors 14 Dec, count 6 Jan, term end 20 Jan) are reclassified as a modelled backtest cycle and marked not live. F2 keeps one clean occasion: **the seating of the new Congress, 3 January** — the moment a chamber becomes something a vanguard can act through or against, with the outgoing Congress's protections lapsing in the same instant.
- **Section E of the internal draft was cut and section F kept**, rewritten as plain English: *Why no receiver is not good news*. The resemblance-table critique was dropped entirely; the panel now states its limits where they are load-bearing.
- No reading, renderer, id or number moved.

### v5.2.0 — the handover panel goes on the T tab, and the resemblance table does not
- **Why.** The rebuild asked for an analogy panel: present state against the fourteen docking cases. Built and previewed internally, it failed its own test.
- **The failure.** Every moment before a rupture has no docking register fired, so *any* pre-event day matches the control set at distance zero. The panel would have printed a nearest analogue every day until an act — reporting the calendar, not the condition. The base rate (1 of 8 fired cases surviving, 7 of 7 controls) is a property of how the corpus was assembled, not a frequency.
- **What ships: sections D and E only, on Tab 5.** Neighbour table, distance ranking and base rate cut. What remains is the mechanism — *an act does not convert itself* — as two cells and an arrow, the right-hand cell carrying the live reading: **handover absent**. The act is not forecast; whether anything exists to receive it is.
- **The second panel is the falsifier.** All three pre-registered trials (1993, 2017, 2018) tested a vanguard that had to *overcome* the state. Today the executive is the vanguard's patron — a configuration the corpus does not contain. Stated on the page, because it bounds what the trials can be cited for.
- **One phrase rewritten for a public reader:** the internal "mirrored vanguard" reads on the board as a street vanguard adjacent to the state rather than opposed to it.
- No reading moved. No renderer, id, fetch or number changed.
- **Promoted to prod with a copy-standards pass.** The h1 tagline ("CASS — the board, tabbed preview") is removed; the tab row and section headings carry that. Four headings were still in the old `2.1 Macro · model state` shape while every other numbered heading reads `2.5 · The digital substrate — outage base rate`; all four (2.1 Macro, 2.2 Micro, 2.3 Finest, 2.4 Flow) now match. Quotation marks were straight in panel prose and curly in the change log; prose is curly throughout, technical strings untouched. `Handover` added to the data dictionary.
- **Deliberately not fixed: section numbers remain out of sequence** (Tab 3 opens on 4, Tab 4 on 3; 2.2, 2.5, 2.6 sit on Tab 5). Renumbering would break every reference in the log and the corpus. Numbers stay as the model's vocabulary; the tab carries position.
- **Two cards closed today; the record panel had drifted from the register.** `record.rows` refused the push at 17 rows against 19 resolved. Rows written for **Iran nuclear test before the midterms** (expired unanswered, date-locked) and the **Hegseth floor vote** (contradicted — a motion to refer carried 211–204; the card had been carried as "late" since 12 Nov, wrong on its own terms). Record now: 19 closed, 10 right, 9 wrong, 1 contradicted, 7 expired unanswered, 1 unmeasured. Both sentences that stated these totals were typed ("Fourteen have closed", "of those seven, only one") and were wrong by two closes; all counts are now computed from `record.json`.

---
### v5.1.0-preview — every section says what it is, what it tells you, and why it is here
- **Why.** Each tab and section opened with a line of flavour text — *what happened, then what the instrument reads*. It set a tone and carried no information. The line is replaced by a **three-cell strip**: **What this is · What it tells us · Why we use it**.
- **Two scales, one pattern.** The strip sits under the title of all seven tabs, and again at section scale (11.8px, dimmer border) on the ten numbered sections — 2.1–2.6 and 3.1–3.4. Stacks to one column under 820px.
- **2.1 lost a third of its wall.** Its opening paragraph listed the four numbers; the definitions moved into the strip, so that paragraph and the next are now one. The rules survive word for word in meaning: not on the same scale, cannot be added or ranked, a reading in one box is not corroboration for another.
- **3.5 and 3.6 skipped deliberately.** Both are folded and already open with what-this-is / what-it-tells prose; a strip would be the third statement of the same sentence.
- **Tab 1:** kicker gone; *What the board is measuring* → **Explainer — What is MGET?**. Copy inside unchanged.
- **Fixed: the change-log count had drifted.** Heading said **29 entries**, table held **39** — typed by hand, never recomputed. The count is now read off the table at load; the heading ships with no typed number.
- No reading moved. No renderer, id, fetch or number changed.

---

### v5.0.0-preview — the board becomes seven tabs, and T gets a tab of its own
- **Why.** The board was organised by function — institutions, absorption, coverage, registers — so a reader who wanted to know what the M leg was doing had to know the model first. It is now organised the way the model is: one tab per leg, plus what happened, what we said, and the reference layer.
- **The seven tabs.** 1 Daily Read and MGET scores · 2 M, cost of the base · 3 G, governance · 4 E, enforcement and absorption · 5 T and Structure · 6 The Record and the Ledger · 7 Reference. A **fixed reading strip** above every tab carries M / G / E / T, legs fired, phase, gate and data date, because tabs hide state as easily as they reveal it.
- **T and Structure is the merge, not a new claim.** The phase clock, 2.2 anchors, the 3.6 instrument register, 2.5 digital substrate and 2.6 elite channel were five places answering one question — *what kind of moment is this*. They are one tab. **3.6 moved rather than being cut**; a pointer stays on the E tab where it used to sit.
- **New: Known gaps** (reference tab). Each leg already prints its blind spot beside its reading; they are now collected so "where is this board blind?" has one answer.
- **New: hash routing.** `#tab-m` is a citable address and every pre-tab anchor (`#sec-2-4`, `#0`) still lands — the handler switches tab, then scrolls.
- **New gate `nav.integrity`:** tab buttons and panes match one for one, every pane reachable, headed and non-empty. A restructure can lose a section without breaking the JSON layer.
- **Not built, and named on the page:** the resemblance panel. Computable at the pattern level now; not as a similarity score, because the leg series are modern-only and thin (Leg 1 n=5, Leg 3 n=2). Tab 1 carries a dashed placeholder with the work order.
- No reading moved. Data layer untouched: 212 pass, 2 warn, 1 FAIL (source uncommitted, cleared by this commit).

### v4.47 — the strait goes on the board, and an anchor that contradicted its own data comes off
- **New gauge: Hormuz tanker throughput.** Panel 2.1, built by `build_chokepoint.py` from IMF PortWatch daily chokepoint crossings, collected daily to `/rool-drive/data/chokepoints/` by `/rool-drive/tools/chokepoint-collector.py`. It reads **0.55 tanker crossings/day in November 2026 against a 48.2/day 2025 baseline — 1.1%**, latest print **2026-11-29** (5-day lag). World tanker crossings across all 28 chokepoints are **84.8%** of baseline, so the barrels were replaced rather than rerouted.
- **The gauge's denominator is the correction.** Leg 1b measured tanker throughput against an **85/day all-vessel** baseline; the tanker baseline is **48.2/day**. The old figure is kept as the secondary series only.
- **A stale claim removed.** The Material leg's energy-chokepoint anchor read "Hormuz constrained, not closed … transit continuing" — carried at 5 daily prints. It said the opposite of the series it sat beside for a month. It now reads the measured state, and the anchor is scored to match. A prose anchor that no generator refreshes is a claim with no expiry date; this one was wrong on the page while the data was right in the file.
- **Why it went unexamined.** The leg carried "no transit print" from 2026-10-31 to 2026-11-29 while a free daily print existed the whole time. The collector schedules at 06:15 UTC daily and records the print date, not the run date, so a lag is visible on the face of the panel instead of reading as a dead series.
- Caveat printed on the panel: AIS visibility degrades under attack and sanctions evasion, so a low print is ambiguous between fewer ships and less reporting.
### v4.46 — a stray `<` in a panel note, and a gate that reads the note rather than its neighbours
- **Regression, third of the same shape in one day, and the quietest.** The 2.4c "How to read it" note was built as a string concatenation, but one term ended `'<+` instead of `'+`. That is still valid JavaScript: `'…carries, ' <+ 'the year…'` parses as a comparison, so the note rendered as the word **`true`** and nothing threw. It shipped in the 2.4c release and survived two deploys.
- **Why every gate missed it.** `debt.nodial` asserts the panel says it carries no dial and feeds no leg, but it reads `dbNote` **plus** the surrounding panel container — the panel's own lede carried both phrases, so the check passed while the note itself was garbage. A check that reads a container cannot police an element inside it.
- **Fixed:** `'+` in `preview.html` (the promoted page is generated from it, so fixing the promoted copy alone would have been reverted on the next run).
- **New gate `render.note-text`:** every `[id$="Note"]` element must render prose — not `true`/`false`/`undefined`/`null`/`NaN`/`[object Object]`/a bare number, and not a fragment under 40 characters. Run against both the pages the generic loop checks and the two v5 boards it skips. It caught the identical defect in `preview.html` on first run, after it had passed 197 checks.
- **Deploy note:** two Pages `deploy` jobs (17:43Z and 17:45Z) failed on the push while `build` succeeded, so the live board served the previous build for ~15 minutes; the post-deploy gate refused to call it updated, as designed. A retrigger commit deployed clean at 207 pass, 0 FAIL.
- No reading moved. The debt-service panel prints **4.11% of GDP**, FY2026, rank 80 of 80, exactly as exported.

### v4.45 — the debt-service panel renders, and a panel can no longer blank the board
- **Regression, second of the same shape in one day.** The 2.4c sparkline was handed rows in the shared `{k,x,v,y,t}` shape, and its read-line function asked for `r.pct`. The mismatch threw inside `mountSpark` on the first `say()`; because the debt panel renders from inside `renderFlowGauges`, the exception reached the outer data-layer catch and replaced the board with "Data layer did not load".
- **Fixed:** the read line uses `r.v`. **Isolated:** `renderDebtService` is called behind its own try/catch and prints its failure on the panel face, so a panel-level throw costs one panel, not the dashboard.
- **New gate `debt.read`:** the sparkline read line must carry a dated fiscal year and a share of GDP after render — the exact seam that broke.
- `debt_service.json` rebuilt from its committed cache: 1947–2026, latest FY2026 at 4.11% of GDP, rank 80 of 80. No reading moved.

### v4.44 — the state's own bill goes on the board, with its failed test attached
- **New section 2.4c.** Federal net interest outlays as a share of GDP, 1947 to FY2026, built by `build_debt_service.py` from FRED `FYOINT` over `GDP` and cached in the repo. It reads **4.11% of GDP** for FY2026, against **2.28%** in FY2016 — up 1.84 points, or 81%, while debt held by the public rose about a sixth. The stock grew modestly; the bill for carrying it did not. Every year in the series is a new high: FY2026 is 80th of 80.
- **It is published as a fiscal fact, not as a signal.** The desk tested the wider ten-metric block this series comes from against the rupture corpus on 2026-12-01 and it **failed**: the composite is 50% explained by the linear year, its peak correlates 0.86 with the window's start year, and the one-line rule "year above 1998" separates the same windows perfectly. Two of fifty-nine years clear one sigma. So the panel carries no dial, moves no leg score, and prints the reason it has no dial rather than leaving the reader to assume one. Verdict object: `/space/backtest/dalio-supply-block-first-backtest.json`.
- **Why it sits beside M anyway.** M is the leg whose text claims a mechanism — cost as a transmission belt arriving in household budgets first. This is the same belt seen from the state end: interest is the price the treasury pays for the base and the one federal line that no appropriations cycle can argue down. The tie to the thesis is the debt-service clock and reserve-currency slack, not a rupture prediction.
- **New gates:** `debt.service` (the rendered big number must equal `debt_service.json`), `debt.series` (bars rendered equal the history length), `debt.nodial` (the panel must print that it carries no dial and feeds no leg), `debt.rank` (rank-of must match the series, recomputed).
- No other reading moved. M 96.6, E 13.9, G 4.4 and T unchanged.

### v4.43 — the data dictionary can no longer take the board down
- **Regression, cause, and it was mine.** The seven v4.42 dictionary entries were appended to the `DICT` literal with trailing double commas on six of them and no comma at all on the seventh. Both are legal JavaScript — `[a],,[b]` is an array elision and `[a][b]` is an index expression — so the page parsed, `DICT` gained `undefined` members, `render()` threw at `DICT.map(r=>r[0])`, and the outer catch around the data layer replaced the entire board with **"Data layer did not load: Cannot read properties of undefined (reading '0')"** above the static shell. Every viewer saw a blank dashboard; 176 pre-push checks were green.
- **Fixed:** the commas are restored and `DICT` evaluates to 50 rows, all three-string. Counted and printed rather than assumed.
- **The dictionary can no longer be a single point of failure.** The `dictBody` render is wrapped, filters non-array rows, and prints how many entries it withheld; a dictionary error can take down the dictionary row, never the board.
- **New gate `dict.entries`:** the gate parses the `DICT` literal out of the promoted page in a sandbox, requires every entry to be a present, three-string row, fails on any hole or elision, fails on a double comma anywhere in the literal, and warns if the dictionary has shrunk below 20 entries. Structural validity of a data literal is now checked as data, not trusted as source.
- No reading moved. M 96.6, E 11.8, G 4.5, T 82 unchanged.

### v4.42 — Leg 2 gets a numerator and still refuses to read
- **New section 2.6.** The three credential series are now on the board, fetched from the NCES Digest of Education Statistics 2023 and parsed at build time by `build_leg2.py` (run inside `sync_data.sh`): J.D. first-professional degrees (18 points, table 324.10), doctor's degrees and master's degrees (45 points each, annual since 1948, table 318.10). Both source tables are cached in the repo, so a failed fetch cannot silently empty the panel.
- **The refusal is the release.** The law numerator peaked in 2012-13 at 47,246 and reads 36,401 for 2021-22 — 23% off peak — which is a fact about the legal profession, not yet a fact about the leg. Master's and doctorates sit at their series maxima. None of it is a pressure reading: a numerator with no denominator and no absorption term is a civilisation trajectory, and level always rises. That is precisely how the A-team leg failed (72% of cases, 9 of 14 non-ruptures). Leg 2 therefore still reports **unpopulated** and the panel prints why.
- **Missing terms named on the panel:** the statutory denominator (authorised judgeships, IPEDS tenure-line faculty, BLS professional-managerial posts — FJC serves its chronology by script, so it needs a parser), absorption (NALP since 1974, SED commitments; no pre-1974 cohort match), and time-to-seat (leg 2c), the outlet half that can be built from dated events in days and would give the leg its first live reading.
- **New gates:** `leg2.panel`, `leg2.channels`, `leg2.trend` (the gate re-derives the log-linear fit independently), `leg2.noclaim` (the leg must read unpopulated and the page must print the word), `leg2.missing`, `leg2.independent`, `leg2.render` per page.
- **Dictionary:** seven terms added — Leg 2 / elite overproduction, Numerator, Denominator, Absorption, Unpopulated, Trend residual, Time-to-seat.
- No other reading moved. M 96.6, E 11.8, G 4.5 and T unchanged; nothing in the model reads this panel.

### v4.41 — M leg refreshed to 2026-11-23; the cost-of-base spike has fully unwound
- `build_m_flow.py --fetch` run against FRED on 2026-11-29. The M index now reads **96.6** for week 2026-W48 (obs 11-23), against **108.4** as of 11-09 — a 12-point gap that was fourteen days of unpublished movement, not a correction.
- **The spike is over, on the tape.** Peak 126.5 on 2026-10-05; four-week delta **−26.0**, one-week −3.3, twelve-week −1.0. Brent 135.51 (10-02) → 91.80 (11-24), −32%; retail gasoline 4.354 → **3.642**; diesel 6.199 → **5.695**. The index is back to June levels (2026-06-15 read 94.9) and remains far above its July trough of 80.4.
- **What this does to the desk's own text:** M's mechanism line — "cost is the transmission belt, arriving in household budgets before it arrives in any statistic" — was written when the belt was tightening. It is now loosening, and a loosening belt is the cheapest available real-world excuse for the "consumer is fine" render that the observation log already carries four instances of. The two facts are recorded together on purpose: a falling M is evidence *for* the household-solvency claim the wire has been mocking, and evidence *against* nothing, because M never claimed prices could not fall.
- No other reading moved. E 11.8 and G 4.5 unchanged; no composite is derived from M.
- Staleness fixes in the same run: `outage_panel.json` re-derived (window still ends 2026-11-13 — see below), `flow_panel.json` and the register rebuilt from `/space`.

**Outage panel — still STALE at 16 days, and that is the honest reading.** No provider-level event with a vendor-stated cause was coded between 11-14 and 11-29, and the wires were re-read to check rather than assumed: the 11-16 Chase item is closed EXCLUDE-SCOPE (own-premises software defect), Gmail/Marriott/Schwab are demand echoes or sub-threshold, NSA Net is a separate (non-vendor) layer, and the 11-19 Chase item is a breach, not an outage. One null worth keeping: GTA VI's global rollout from 11-18 — flagged in the 11-18 wire as the quarter's largest voluntary load test against a Cloudflare 5xx window — produced **no** provider event. The gate stays advisory and the panel keeps printing STALE.

### v4.37 — section 2.5 (digital substrate) promoted to the live board
- The substrate tracker approved at 12:36 today is now on the live board: frequency (8 / 13 / 19 events by year), severity (median 16h25m → 5h45m, flat tail), composition (power and cooling 1 → 5), legibility (2 of 60 deliberate attack, rendered as a floor with the dwell caveat). No dial, no composite, no input to M, G, E or T.
- `build_outage.py` generates `outage_panel.json` from `outage_ledger.csv`; every figure on the panel is computed, so a hand-typed number cannot drift from the source.
- `obs.*` guard family (12 checks) enforces the design decision: `obs.independent` FAILs if any leg starts reading the panel, `obs.ledger` recomputes the CSV, `obs.breadth` holds the "one event, many symptoms" banner, and `obs.floor_render` / `obs.dwell_render` FAIL if the floor word or dwell caveat is stripped from the rendered page.
- New guard `promote.prose`: a promoted page may not print text denying its own promotion. Caught because v4.36 shipped live carrying "the promoted page does not carry the section yet, because this is a staging build awaiting approval" — true when written, false when shipped, and no check looked.
- Ledger staleness is honest, not hidden: `obs.fresh` accepts the last row (2026-11-12) at 5 days and the panel prints STALE past 7. Two events from the 11-13 → 11-17 cluster (FAA FTI, Chase) are pending admission, filed separately.

### v4.31 — restructure promoted to the live board
- The live board is now generated from `preview.html` on every sync (`sync_data.sh`, PROMOTION block): staging bar stripped, title changed, `v4.31-preview` → `v4.31`. The file the gate reads is the file that ships.
- `index.html` redirects to `Internal Telemetry.html`, which now serves the restructured board instead of the pre-restructure page.
- MGET ledger backfilled for 2026-11-10 and 2026-11-11 (six entries): Hegseth referral 211-204 (G, confirms), Jordan minority leader (T, strains), Pentagon briefing-room removal threat (E, confirms), Scharf oversight letter (G, confirms), cabinet military housing and FORTRESS (T, strains, falsifier dated), USDA SNAP proposed rule (M, neutral).
- Flow gauges M/G/E, folded methodology blocks, bordered folds, container fix, computed register and ledger counts ship with it.

### Hand-typed counts replaced with computed ones; Daily Read takes two late stories (v4.31-preview)
- Register note: "twelve cards carry an outcome… 21% / 17%" was static prose beside a live table that now reads 14 resolutions, 10 of them on scorable cards. The note is computed from the export on every run, both rates with their own denominators.
- Wire-ledger note: "469 entries" → reads the export (487).
- Daily Read: two cards filed since the morning edition — cabinet members in base housing (09:15), the White House letter on criminal exposure for oversight (09:05).
- No reading changed.

### Content wrapper restored — sections 3.6–9 were outside the page column (v4.30-preview)
- A stray `</div>` at the end of 3.5 closed `.wrap` early, so every block from 3.6 to section 9 rendered outside the container: flush to the viewport edge, no gutters, full-bleed headings. That is the misalignment seen on section 9.
- Removed the stray closer; the wrapper now spans sections 1–9 and closes at the foot of the page.
- Folded blocks boxed (v4.29) — bordered cards, cue right-aligned, body padding on every fold.
- No reading changed.

### Reference sections folded, change log tabulated (v4.29-preview)
- **Sections 4, 5 and 7 folded closed** (institutional coverage, registers, data dictionary). Full headings stay on the closed lines; a lead note above section 4 says they are reference material.
- **Section 8 rebuilt as a table**: date / version / what changed, newest first, 22 entries. The two newest entries had been loose outside the panel with the rest inside it, so ordering was broken at the top.
- **Breaks added inside entries**: numbered sub-points and bold lead-ins break onto their own lines.
- No reading changed.

### Section 3's working papers folded away (v4.28-preview)
- **3.5 corpus composition, 3.6 instrument register, 3.7 base rate, 3.8 S&H panel, 3.9 blind draw and 3.10 replication now sit in collapsible folds**, closed by default. Each fold keeps its numbered heading and date as the summary line, with an OPEN/CLOSE cue.
- **Nothing removed.** The lay reader meets 3.1–3.4 (rate, direction, function, what would falsify it); the reader who wants to challenge the model opens the folds.
- **The how-to-read note now says so**: everything below 3.4 is the instrument's working papers, folded, nothing hidden and nothing needs opening to read the board.
- No reading changed.

## 2026-11-11

### Section 3 says how to read it (v4.27-preview)
- **Heading subtitle removed.** "3 · Absorption velocity — the other thing the instrument could not see" is now "3 · Absorption velocity". The subtitle described the section's history to the analyst, not its contents to a reader.
- **Plain-language note added at the top of the panel**: specimens per week is the number that does the work (33 this week, 8 the week before); it is not a score, is not comparable to section 2, and measures how fast the audience that would have to accept force is being prepared rather than how cruel the feed is. Both limits stated in the note — the desk decides what counts as a specimen, and the series only begins at W38.
- No reading changed.

## 2026-11-11

### Flow gauges for M, G and E — and T named as the leg without one (v4.26-preview)
- **M gets a series for the first time.** `build_m_flow.py` indexes Brent (DCOILBRENTEU), retail gasoline (GASREGW) and diesel (GASDESW) to the week of 2026-06-01 = 100, weighted 0.5/0.3/0.2, from a committed FRED cache (`m_flow_cache.json`). Runs inside `sync_data.sh`. Current: 108.4, down from a 126.5 peak (week of 2026-10-05).
- **Three matching gauge cards** open 2.4: big number, one bar per observation with hover/tab read-out, three key figures, and a "how to read it" note in plain terms.
- **T is stated as the leg that cannot carry a gauge**, with the reason, rather than silently omitted.
- **Section restructured**: 2.4a is the M weekly table, 2.4b holds the E and G detail panels. The lead now says the three readings are the same as the 2.1 row at working resolution.
- **Denominator note added** across all three: the desk controls every denominator, so a rate can move because the world moved or because the recording did.
- **Collapsed-denominator caveat on the cards themselves**: where the latest month was written in under 60% of the previous month's volume (Nov: 20 entries vs 189), the G and E cards say so in their own note rather than printing an inflated per-hundred figure.

## 2026-11-11

### Gap row removed from 2.2 (v4.25-preview)
- **The gap marker is gone from all four legs.** It compared the anchor-computed load against the original hand-set number — a migration artefact, not a reading. The hand-set numbers predate the current model and have no standing against it, so the difference reads as a finding to anyone who wasn't here for the cutover.
- **Two notes removed with it**: the ±5 quantisation note (M, E) and the vacuous-identity note (G). Both existed only to explain the gap.
- **Live board reads kept**, and the panel note now says it retires at cutover and that the computed load is the reading the model runs on.
- **T's note keeps its substance** — 82 had no anchors behind it, 40 is what four anchored questions produce — with the −42 subtraction removed.
- No reading changed.

## 2026-11-10

### 2.3 gauges removed, table promoted (v4.24-preview)
- **The twelve gauges are gone.** They restated the table below them at three times the height, and each needle could only be read against its own arc — twelve separate scales where the panel's whole job is ranking. The table already shared a left edge.
- **Table sorted worst-first.** Civil Service at 91 was sixth row down; the reader's first question is what is worst.
- **Tick at 80 on every bar**, so Critical is a mark on the scale rather than a word in the last column.
- **Δ moved to the bar's end** as a small numeral (green better, amber worse, violet "new"), replacing its own column.
- **Set-v2 comparability stated in the note**: the mean and Critical share break at the 8→12 dial change; the individual scores do not.

### Institutional withdrawals renamed, plus a reading guide for the whole macro row (v4.23-preview)
- **"Legitimation flow" renamed "Institutional withdrawals"** at both 2.1 and 2.4-g. The model register word is why it was opaque: nobody arrives knowing that "legitimation flow" counts refusals.
- **The card now says how to read it**: what is being counted, why the big number is a rate and not the running total, why the ratio 13:1 matters more than either count, why the 25-per-100 must be ignored this month (20 entries written against 189), and that two months is a level with no baseline.
- **New section intro at 2.1** answering what the four macro numbers mean together: four different questions, four different scales and clocks, higher-is-worse as the only shared property, and the row's single purpose — pressure against the capacity to resist.

### Institutional stock renamed to Institutional Pressure, with a reading guide (v4.22-preview)
- **Card renamed "Institutional Pressure."** STOCK stays as the register tag — that is the model's language, and the label is the reader's.
- **The note now says how to read it** rather than how the number is derived: what the 0–100 scale asks (how far a body has been captured), why an average across 12 bodies hides the composition (8 at Critical, 4 at Warning, nothing below), why the worst dial — Civil Service at 91 — is the reading to watch, and what the card cannot show (speed of movement, which only appears in per-dial deltas at 2.3).
- All counts derive at render time from the dial set, including the Critical share.

### The board opens by saying what it is measuring (v4.21-preview)
- **The enforcement-flow note now explains how to read the card.** Four beats: what the bars count, why they fall (the denominator is the writing, which rose tenfold), what the window can actually support (only the two months where attention held level), and what would settle it. The last line names the instrument's weakness — the desk's own attention is the ruler.
- Month labels are spelled out ("May 2026", not "05/26"); the beats are separated as paragraphs rather than run together.
- Every figure in the note is read off the series at render time.
- **Enforcement flow is now readable without the method section.** A six-bar sparkline sits under the number, one bar per month, scaled to the controlled rate. Hover, tab or tap a bar and the line beneath reads that month back in plain terms — "2026-07 — 7 enforcement events against 18 entries written that month, or 38.9 per hundred entries." The peak month is marked; the rest are neutral. Clicking a bar jumps to that month's row at 2.4, which flashes.
- **The note leads with what the movement means** before it quotes the statistics. Raw count and rate fall in opposite directions across the window, which looks like a contradiction until the denominator is stated; the note now says it in two sentences.
- Everything above is derived at render time from `data.flow_panel`, which the export regenerates. No new hand-set numbers.
- **Legs fired now lists its legs.** Under the phase line, one row per leg — letter, name, FIRED or ABSENT — so "3 of 4" can be read without scrolling to 2.2. No load figures in the rows on purpose: a leg can carry 82 and read ABSENT, and printing the score beside the state invites exactly that conflation.
- **Each row defines its leg on hover**, tap and focus: the plain-language line from `data.json mget.legs[].plain` first, then the canonical `/space/term` definition, so the tooltip is generated in both halves and the term gate still resolves it.
- **Removed the build commentary at the top of Model updates** — "This is the proposed layout running on real data…" That paragraph described the state of the build to the operator, not to a reader. The section now opens on what was learned from the old model.
- Panel formerly titled **"About this page"** renamed **"Model updates"** (16:30 ET). The panel's content is no longer a note about the page's layout; it is the record of what the model changed and why, sitting directly under the theory it belongs to. The old title described the container, the new one describes the contents.
- New opening section before "About this page": **MGET stated in four plain-language paragraphs** — the enclosing force and the resistance it provokes, the mutation lineage (slavery → feudalism → capitalism → algorithmic enclosure), the crisis point Strauss and Howe call a turning, and the three-way unification: S&H supply the period and phase language, Turchin the measurable drivers, Polanyi the shape of the reaction. Nobody had joined them; that is the claim.
- The section closes on the standard the instrument is held to: **the theory must be wrong in public**, with three stated falsifiers — a turning indistinguishable from ordinary institutional wear, a resistance that fails to appear where enclosure is deepest, and a crisis arriving with no prior loss of legitimacy.
- Editorial corrections carried in from drafting: "citizens" → "people" (slavery enclosed property, not citizens), "measurable" restored to the definition of enclosure (measurement precedes commodification and is what links the four mutations), and "applies S&H to Turchin and Polanyi" rewritten as an assembly of three components rather than one applied to two.
- No numbers changed. Daily Read remains section 1; this is framing above it.

## 2026-11-06

### Belief ledger becomes section 0 — first major change since v1 (v4.14-preview)
- The board now opens on **what it used to claim**. Seven v1 statements, the test that moved each, and the verdict: calendar **downgraded** (failed its first out-of-sample test), continental windows **withdrawn** (RR 2.44→5.74 on start-year choice alone), window independence **refuted** (tautological inside English history), corpus-as-population **revised**, legs 1–2 and leg 4 **rebuilt**, velocity **split**.
- Backing objects: `/space/belief_ledger` — one object per row, verdicts never deleted, changed only by a later dated test. Rule: `/space/protocol/belief-ledger.json`.
- Five open commitments carry a falsifier and a scoring date. An experiment run in public without a stop condition becomes permanent framing.
- **Snapshotting begins.** Any build making a structural model change is frozen before it ships — leg added/removed/redefined, instrument rebuilt, deck or calendar thesis altered, or a change to what the board claims. Routine data refreshes and new readings on unchanged instruments are not snapshotted (rule narrowed 19:03: archiving every reading change implied every number shift was a model revision). listed in the internal archive (not published). Two snapshots: `2026-11-06-1755-v4.13-preview.html`, `2026-11-06-1802-v4.14-preview.html`. Snapshots are immutable, stay on the machine, and are excluded from this repo; corrections go in the next one.
- No numbers were recomputed in this build. This is a record-keeping release, and it is the one that makes the rest checkable.


### Four legs instrumented — two on external baselines, one on a stored register (v4.9-preview)
- Legs 1 and 2 were **specified but empty**: leg 1 needed `repression_event.processing_status/.resolution_date/.processor`, which no record has; leg 2 needed seatings, which do not exist in `/space` at all, so its denominator was structurally zero. Both now read **external series that already cover the period**, and neither depends on this desk noticing anything.
- **Leg 1 baseline, 26 years** — nationwide injunctions. Harvard Law Review counts 6 (2001–08) and 12 (2009–16) under a narrower definition; CRS R48467 gives 86 (2017–20) and 28 (2021–24); CRS R48476 gives 25 in the first 100 days of 2025, ~91 annualised. **The definition breaks at 2017**, so the pre-2017 years are shown as a band (≤1.5/yr) and never joined to the later points. The 2025 figure is labelled an **estimate**, not a realised count.
- **Leg 2 baseline, 45 years** — Tenpas/Brookings senior-staff turnover: 9% (Obama y1), 17% (Reagan y1, previous record), 34% (Trump I y1), ~56% cumulative (Trump II at ~20 months, **not yet comparable to a year-one figure**). The rate is published; the claim resting on it is not — displacement needs an exit-type split (forced / pressured / promoted / voluntary) that has not been coded.
- **Leg 4 register stored.** The 14 scored docking cases existed only as prose in a note body, so the board printed "14 scored candidate acts" and no code could count them. One object per case in `/space/docking_case` (14 fields → `d_fired`, `direction`, `order_survived`): **7 of 14 fired, 0 of 7 false alarms, direction 6 replacement / 1 restoration.**
- Leg 3 unchanged: 56% fence share on 6 of 9 assigned firms, one observation, no series.
- Register line now reads **1 of 4 fired, 4 of 4 instrumented, 2 of 4 thin** — replacing "1 of 4 legs measured", which is no longer true.
- No gate-bearing generated file changed; `data.json` untouched and this build was not pushed.


## 2026-11-04

### Direction fix + `prose.panel-direction` gate rule (v3.11.5)
- Two places said the **Institutional Stress dials were "above"** — the Governance explainer and the panel footer. Model State renders first, so the dials sit **below**. Both now read "below"; `mget_state.json` derivation wording aligned.
- New gate rule `prose.panel-direction`: every direction word about a named panel is read against actual document order and **fails the run on a mismatch**. Fault-injected (reintroducing "above" fails at byte 9171; restoring passes).
- No numbers changed — a reading error, not a measurement error.

### Leg 4 docking test — a gauge with no moment cannot fire (v3.11.4)
- Leg 4 carried nine words for "not fired" (ABSENT, HOLD, STABLE, EROSION, ANTI-ALIGNED, PENDING, SPLIT) and **no definition of the moment it would fire on**, so it was adjudicated by adjective rather than by act. That is why 82 load could sit beside absence with no stated boundary.
- State now fires on the first dated act satisfying **D1–D4** (`/space/protocol/leg4-docking-test.json`): a refusal that sticks for 30 days; organised vanguard endorsement of a replacement authority; a veto institution removing executive capacity rather than delaying it; a transfer act that completes. **Persistence:** holds only if a second dock lands within 90 days; a single dock is a tremor and reverts.
- Supersedes the earlier count test (3+ months, 5+ named defections), which had duration but no moment.
- Re-coded against 25 corpus cases: nine adjectives → three states, **6 verdicts that used a non-absent word fell to ABSENT** for want of a dated act, **0 of 7** null years and designed false-positive traps fired (MacArthur 1951, court-packing 1937, impeachment 1998-99, 2017, 1993, 2022, 2018).
- Boundary case recorded in the definition: **1890–1914** scored leg 4 absent and the order ruptured anyway — by external capture, not vanguard replacement.
- No card field added, so no dictionary entry required; `mget_state.json` T `definition`, `why` and the threshold `basis` rewritten.

### Confirmation badge and lead delta (v3.11.3)
- Resolved cards carry a badge in the headline row: `✓ CONFIRMED`, `✗ MISSED`, `● HELD OPEN`; dashed amber = same-day registration.
- Each resolved card prints its **lead delta** (forecast date → confirmation date) and window margin.
- **Confirmation ledger** strip: 6/12 scored hit rate, 51d median lead (same-day excluded), 6/12 confirmed inside window, 4 same-day calls, 2 past-window resolutions.
- New gate rules `confirmation.badge`, `confirmation.lead`, `confirmation.dates` — all fault-injected (badges stripped → 3 FAILs; resolution_date backdated before date_made → `resolved before written`).

### Literal escape guard (v3.11.2)
- 18 literal `\uXXXX` escapes were rendering as text in the Model State panel ("100 \u00d7 the mean"). Decoded in prose; same class of leak cleaned from five `/space` records.
- New gate rule `prose.no-literal-escapes` checks **rendered** prose only, so escapes inside script source (regex classes, ▲▼ glyphs) are untouched. Fault-injected: 1 injected escape → FAIL, then removed.

### Register-drift warning fixed (v3.11.1)
- The drift check parsed baked per-card percentages from the page, but the register renders live from `data.json` — so 83 scored cards read as "off-register" on every run with nothing wrong. Now compares against `data.json.predictions` and names its source in the output.
- Upload protocol written into `README.md`: footer version, change log (page + CHANGELOG.md), Data Dictionary, version consistency across all four places, gate order after every pull.

### Model State definitions (v3.11.0)
- State and load separated on the panel. Each gauge prints the leg's operational state (FIRED / ABSENT / CONTESTED) beside its load, so a load of 82 with leg 4 absent reads as "conditions heavy, threshold not crossed" rather than "nearly fired."
- LOAD defined on the panel and in the Data Dictionary: 100 × mean of four named anchors, each 0–5 on a fixed six-point scale; an anchor without a cited observable cannot score above 2; equal weights stated as a design choice. Bands are display-only and can never produce a state.
- Cards explicitly do not feed load. Card-mass weighting was computed and rejected (it would rank Governance first, Enclosure last — attention priced as evidence).
- Data Dictionary gained: Model State, the four legs with their canon attributions (Tainter / Turchin / Polanyi / vanguard alignment), Load, State, Gate, Lane prices, Register load.
- `node verify_prod.js` gate extended: `docs.changelog` asserts the footer version appears in a change-log entry, `docs.dictionary` asserts every published card field has an entry.
- Staging-only runs are now first-class: `STAGING_ONLY=1 ./sync_data.sh` skips the prod push and is exempted from `deploy.match` (which otherwise compares against the prod URL and fails by construction). Approval is still a human step, not a flag default.

### Model State — MGET (v3.10.0)
- New panel above Institutional Stress: four leg dials (Material, Governance, Enclosure, Turning), each with a plain-language explainer box and a stated derivation, plus the 3-of-4 gate row and the 90-day lane prices.
- All 88 forecast cards now carry a `leg_primary` classifier in /space (`M`/`G`/`E`/`T`/`N`). Register load is derived at sync from those fields, never hand-typed.
- Governance dial derives from the mean of the eight institutional dials so the two panels cannot disagree.
- `mget_state.json` is the hand-edited source of truth, imported into `data.json.mget` each run — same arrangement as `institutions.json`. Sync never rewrites a dial, and warns if the lane partition stops summing to 100.

## 2026-10-14

### Infrastructure: GitHub Pages → Cloudflare Pages migration (15:00–15:15 ET)
- Migrated hosting to Cloudflare Pages (Git integration, no build step; publishes `main` on every push). Custom domain `dash.cass-intelligence.com` activated on Cloudflare; GitHub Pages unpublished and custom domain detached on GitHub. `CNAME` removed from repo.
- Root cause of migration: GitHub Pages deployment-lock corruption — repeated 400 "in progress" errors on the `github-pages` environment (runs #759–#765), unrecoverable via requeue, rerun, empty commits, or deleting the zombie run.

### Dashboard fixes
- **v3.7.0** (12:32 ET): added Institutional Stress gauges — SVG dials rendered live from `institutions.json` (fallback: baked overlay).
- 14:40 ET: unified needle/arc trig convention (needles were pegged at wrong end of arc; now 0 = left, 100 = right).
- **v3.7.1** (15:19 ET): bands now derived from score in the renderer (single source of truth) — label, color, and needle can no longer disagree. Election Offices (73) and Congress (72) recalibrated Critical → **Warning** per the reference guide (60–74 = Warning).
- 15:31 ET: fixed missing-paren syntax error from the band-derivation edit (panel rendered empty).
- 15:33 ET: needle + hub changed to black so the needle stays visible over the Critical band.
- 12:27 ET: `archive.html` added to the sync add-list (was 404 on live).
- 12:09 ET: added searchable Daily Read archive (`archive.html`) with auto-archive step in the daily sync (owner-approved).

### Protocol
- Push protocol amended after the lock incidents: batch commits into a single push; never cancel/requeue mid-flight (cancellation mid-deploy is what creates the phantom lock); syntax-check all script blocks before push.

## 2026-11-20 — the 13–19 November cluster is archived

Owner instruction: the cluster goes to the archive. The base-rate series stays at 60 codable events with 2026-11-12 as its newest row — the window is preserved, not admitted.

- `Research/Outage Base Rate/Cluster 2026-11-13 to 2026-11-19.md` — the window in order, with the promotion test for every row.
- `Cluster 2026-11-13 to 2026-11-19 (excluded).csv` — same columns as the ledger plus `status` and `reason`, so any row can be promoted on evidence rather than on date proximity.
- `/space/archive/outage-cluster-2026-11-13-to-2026-11-19` — structured record.
- The STALE banner now names the cadence and points at the archive, so a reader who sees an eight-day gap learns why it is eight days rather than assuming the tracker fell behind.

Open item flagged, not resolved: the 11-17 decomposition proposed admitting FAA FTI and Chase. Neither was ever added and nothing records why. If admitted, the series is 62 and the newest row 11-16.

# Decisions, session 2 (reclamation) of the Makoko redo

Format: decision, options considered, choice, reason. No question was put to the user; conservative, reversible options were taken.

**D1 Branch.** Worktree arrived on `claude/redo-reclamation-637640`; `redo-reclamation` was created from it (same commit as `redo-clearing` 66ce2b8).
**D2 Reuse.** `redo/reuse_check.py` re-run: 2754 rows match, 12 have no hash. `redo/rdio.py` and `s2pick.py` were read and reused (loaders only; S1 files are hash-checked at load).
**D3 Index.** Options: NDVI (no NIR saved), SWIR alone, MNDWI. Chosen MNDWI from green and SWIR with reflectance = DN x 0.0001 - 0.1 (offset read from the saved catalogue). The earlier picture code used raw DN, which is fine for pictures, not for an index.
**D4 No new download.** Options: fetch green and SWIR for the dates that have only the cloud layer; use what exists. The earlier stage 2 kept every date with at least 1% clear window, so the missing bands are dates that were nearly all cloud (or second items on a date). Chosen: no download; the table counts them per month.
**D5 AOI-R.** A box (cols 100 to 329, rows 100 to 359) that holds session 1's box with at least 30 cells of margin and spans both sides of the bridge. Options: session 1's box only (would miss fill beside it); the whole window (more false detections). My choice, not a boundary.
**D6 Optical baseline Sept to Nov 2025.** Options: Oct 2025 only (one or two usable dates); Sept to Nov (five usable dates). Chosen Sept to Nov; cost: land made before December 2025 is in the baseline.
**D7 Persistence.** Land-like in at least 2 of the last 3 usable dates and on the newest. Options: single newest date (tide and haze flip it); all 3. Fixed by design, not tuned; the test shows that dropping it is caught.
**D8 Precision over recall (R18).** Same reason as session 1. Consequence: minimum group of 25 cells and the loosest T on the grid edge; patches under 0.25 ha cannot be flagged.
**D9 A1 relative index (before any result).** The control-water MNDWI varied from about 0.03 to 0.79 between dates; a fixed threshold would call water land. The water reference of each date is subtracted. Cost: assumes the lagoon control box is stable water and represents the scene.
**D10 Haze guard dropped (A1).** With the robust SD of 0.23 it removed no date; the normalisation does the job; replaced by a minimum of 2000 clear reference cells.
**D11 Answer-key families.** S2 coverage is continuous only from 2023-12, so four 3-month-baseline families with 12 monthly steps. H1 turned out to have one usable baseline date and therefore no footprint; kept in the tables and flagged, not replaced (changing families after seeing results would be tuning).
**D12 Speed-up of the grid.** The threshold-free parts (median, newest value) are computed once per family and month and reused across the 45 grid points (`after_stats`); the first slow version gave the same numbers where compared and the test passes on both.
**D13 A2 (after the first target run).** The first target run gave 115 cells in AOI-R, all "mixed before". A stable-land null (real land, nothing injected) showed the first rule flags up to 97% (validation) and 45% (held out) of untouched land at some month-end. Options: keep the first rule and report 1 ha; restrict to open-water origin; drop the project. Chosen: restrict the headline to open-water origin, report the first-run figure as a pre-amendment result, and say plainly that this was decided after seeing the first target output. Known-error rule: a number that rests on an unreliable class must not stand as a headline.
**D14 Descriptive surface state (A2 item 3).** Because the headline is empty and cannot answer "does reclaimed land overlap the cleared area", the median index and VV over session 1's flagged cells are shown with no threshold. It is descriptive, not a detector.
**D15 A3 labels.** With no footprint cells, the label sample is session 1 flagged cells and baseline open-water cells. Labels L/W/U for the centre of the after chip. My labels are first; the user's sheet is blank.
**D16 Overlap map.** Session 1's `flagged_final_cells.csv` (final composite 2026-09-27 to 2026-11-02), not the per-period maps; stated with its limits.
**D17 Ground evidence.** Two searches after the measurement code was committed; list only, nothing opened (the tool returns summaries). See `GROUND_EVIDENCE_R01_RECLAMATION.md`.
**D18 Dates.** Optical data to 2026-11-20 (usable to 2026-11-15); S1 to 2026-11-02. November 2026 is a part month. The table gives, per month, the dates used and the age of the newest.
**D19 Rounding.** Areas to the nearest 0.5 ha, labelled "about"; cell counts in files as counts (R24).
**D20 Files named `footprint_*`.** Outcome-neutral names; `footprint_polygons.geojson` holds window cells outside AOI-R (AOI-R is empty), which are mostly of the control-water or edge type and are not claimed as reclamation.

## Wording log (rule 36, fresh-subagent cross-check)
A fresh subagent with no session context read only the text of the report (pictures removed) and rules R01, R04 to R06, R10, R11, R17 to R19, R21 to R24, R27, R31. It raised 15 problems; all were applied:
1. "cleared area looks like open water ... not like filled land" replaced by wording about session 1's flagged cells, "does not show what happened ... does not exclude fill"; heading renamed.
2. The causal remark about "leftover material and debris" removed ("the data do not say why").
3. The headline now starts with "this rule flagged no cells ... That does not show that nothing was filled" and lists the reasons (open-water origin only, stilted housing untested, wet fresh fill, patches under 0.25 ha, precision favoured, a looser setting not tried).
4. Areas and counts: about-figures to 0.5 ha or the hundred/thousand in the text; exact counts stay in the CSV files; month table shows ha, not cell counts (control-box counts stay as counts).
5. "about 0.0 ha" and "at most 0 cells" replaced by "no cells" (stated with the 0.25 ha detection limit).
6. Month table relabelled "state as of the dates listed"; added that a month with no new usable date repeats the earlier state and is not a new observation.
7. Overlap table of 12 identical rows replaced by one paragraph (session 1's map is one composite, not dated per month); per-month rows stay in the CSV.
8. Control-water cells: "the cause is not known"; the report says the real-period false-detection rate is higher than the 0 to 0.14% of the tests.
9. Window figure rounded (about 3 ha), said to be unchecked, not findings of fill, with the control-water part named.
10. "Lower bound" qualified ("more likely ... if the rule works as intended"); the untried looser setting said to possibly find more.
11. Held-out: only H2 usable and not independent; "weak support".
12. Labels: one labeller who knew the purpose; "roughly 90% to 100%" instead of a Wilson interval; not a proof of no fill.
13. Overlap wording: "none to report ... not evidence for or against session 1's map".
14. Title and h1 made neutral ("screening for loss of open-water signal").
15. Ground evidence: "may be about different places or times"; not opened, not evidence; names of agencies dropped from the report body (they remain in the evidence list file).

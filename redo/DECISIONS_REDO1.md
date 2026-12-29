# Decisions, session 1 (clearing) of the Makoko redo

Format: decision, options considered, choice, reason. No question was put to the user except for the login (typed in a
terminal tab); conservative, reversible options were taken.

**D1 Branch.** The worktree arrived on `claude/redo-clearing-6643e7`; I created `redo-clearing` from it (same commit 5ba52fb as `redo-base`).
**D2 Reuse.** Re-ran `redo/reuse_check.py`: every S1 and S2 file matched. Loaders (`redo/rdio.py`) re-hash each S1 file against its register and refuse a mismatch.
**D3 Own download script.** Options: run `mk/download_s1_ext.py` as is; edit it; write `redo/download_s1_redo.py`. Chosen: a new script adapted from it, because the originals import `mk/config.py` (quarantined: thresholds) for the request window. The window is read from the existing rasters instead. The login is typed by the user in a terminal; no login file is read.
**D4 Sensor change.** The catalogue shows S1A passes end 2026-06-28; S1D passes (same relative orbit, ascending, IW) follow from 2026-07-05. Options: stop at 2026-06-28 (leaves 4 months missing); include S1D. Chosen: include S1D and check control levels (CHECKS C9). Catalogue was queried first S1A-only (a request, saved nowhere, visible in the log), then all platforms in monthly chunks because the catalogue returns at most 100 products.
**D5 AOI.** OSM has no polygon for Makoko, only a place point. Options: buffer around that point; a box drawn on imagery; the whole window. Chosen: a box drawn by eye on a Nov 2025 S2 picture and an S1 composite, fixed before measuring; the whole window is reported separately.
**D6 Baseline.** Last three scenes to 2025-10-31, so that the study period (Nov 2025 on) is entirely "after". Option: the Nov 2025 scenes; rejected because clearing could have begun inside them.
**D7 Composite and smoothing.** Mean of 3 scenes' linear power plus a 3 x 3 box: the speckle handling is mine, stated and tested, instead of a filter applied at download. Cost: effective resolution about 30 m, small clearings invisible.
**D8 Zeros floored at -40 dB.** Exact zeros over calm water were first dropped, leaving holes in the water; flooring keeps them and changes nothing over land.
**D9 Built-up split.** Otsu split of the baseline histogram, computed by code for each baseline, instead of a typed dB value.
**D10 Precision over recall (R18).** An overstated area is the costlier error in a rights case; misses are disclosed as a lower bound. Rule for choosing DROP and MIN_CELLS fixed in the pre-registration. The selected point (3 dB, 9 cells) is at the edge of the grid; a lower drop was not tried because the grid was pre-registered. A later grid extension would be a new, disclosed choice.
**D11 Accuracy design (R17).** Validation = base years 2021 and 2022; held-out = 2023 and 2024. Truth = synthetic clearing injected into control areas (replacement by water pixels of the same scene, or -6 dB) plus null pairs. Options: hand-drawn real demolition outlines (none available to me without peeking at old results); using S2 labels to tune (circular).
**D12 Controls.** Two boxes of dense mainland, assumed stable; unverified.
**D13 Labels (R10 to R14).** 40 flagged and 40 unflagged random built-up AOI cells requested; the 8-cell spacing rule left 29 flagged cells (the flagged zone is small), 40 unflagged. Labelled blind to flag status by me, from S2 before (2025-11-10) and after (2026-10-13). The labelling rule (G, S, U) turned out loose: about half of the unflagged clear cells were also called G. Reported as is; recall is not estimated from labels (the weighted figure in `label_stats.json` is not used in the report). The label key was opened only after labelling.
**D14 S2 pictures.** Only green, SWIR and cloud layer exist for most dates, so pictures are false colour. Picture date = clearest item within 6, then 20, then 40 days of the radar period; actual date printed.
**D15 Distance to the line.** Corridor width unknown. Pre-registered half-widths 10, 20, 30 m; 100 m added post hoc because the press reports a 100 m figure (flagged as post hoc in the code and report).
**D16 Persistence.** Added after seeing large cell turnover between periods; reported as descriptive and not pre-registered.
**D17 Ground evidence.** Two web searches after the result was computed (R01 list only); nothing from them was used in the measurement. Search tool returns captions only.
**D18 Report wording.** "consistent with loss of built-up signal", approximate areas to the nearest 0.5 ha, ranges not days, limits on the page.
**D19 Labels sheet protection.** `redo/labels.py` refuses to overwrite `label_sheet.csv` once the user has filled a label.
**D20 Dates.** The measurement uses data to 2026-11-02 (the last pass available in the catalogue when downloaded on 2026-11-22). S2 to 2026-11-20 exists but the S2 picture for the last period is 2026-10-13 (clearest).

## Wording log (rule 36, fresh-subagent cross-check)
A fresh subagent with no session context read only the text of the report and rules R04, R05, R06, R17, R19, R22 to R24, R27, R01, R31. It raised 12 problems. All were applied:
1. "where a community was cleared" replaced by "where radar change consistent with clearing was detected".
2. "most likely an under-count" replaced: the figure could be too low or too high, net direction unknown.
3. Outcome-asserting names: title reworded; result files renamed `flagged_final_cells.csv`, `flagged_polygons.geojson`. (The code function is still named `cleared`, and the report keeps the word "cleared" only in the rule definition and the periods label of the data.)
4. Area: "about", nearest 0.5 ha stated, cell count rounded to the hundred in the text, range across periods 3 to 9 given.
5. Timing: "first detected", "not necessarily when clearing happened", season caveat added.
6. Distances rounded to the nearest 5 m and called approximate; percentages beyond 30 and 100 m instead of counts.
7. Label result worded as "looked darker or less built-up", "not a measured precision for demolition".
8. Control false-detection rate: "up to about twice the held-out figure", controls only assumed stable.
9. Table label "share of injected cells found (recall)"; note that controls are mainland, not water settlement.
10. Composite spans (20 to 37 days) are now a table column.
11. Persistence caveat (periods 1 and 2 near zero).
12. Personal detail about the user removed from the report; "reviewed by no independent remote-sensing expert" stated.
Also applied: the swing of the AOI figure between periods (and cells dropping out) is stated beside the headline; optical dates repeated in captions; "Nov 2025" removed from the title.
Not changed: the file column `ha_aoi_approx` is rounded to 0.5 ha by design (the report says so). The reviewer's remark that period 1 shows 17 control cells (0.05%) is right; the text's "0.00%" is the minimum over periods (period 2 has none).

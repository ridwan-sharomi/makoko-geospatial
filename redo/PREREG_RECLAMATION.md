# Pre-registration: reclamation footprint (session 2, branch `redo-reclamation`)

Written and committed before any change map, footprint, threshold result or accuracy figure was computed. Rules: R04, R05, R06,
R16 to R19, R21, R23, R24, U01, U07 to U11. The session is blind to the quarantine list (RULESET_v2.md section 2); every file
opened is listed in `redo/CHECKS_REDO2.md`.

What I looked at before writing this (so a reader can judge what the design could have been tuned to): session 1's frozen
result files and tools (not quarantined); the list of saved S2 items with their clear share of the whole window (a table of
dates, no change); the item metadata in the saved STAC catalogue (processing baseline, scale 0.0001, offset -0.1, SWIR native
20 m); and three full-window pictures, S2 2025-11-17, 2026-06-23 and 2026-11-15, each as false colour and as MNDWI, looked at by
eye (they did not let me tell where fill happened). No difference map, no footprint and no threshold had been computed.

## 1. Question
Month by month from December 2025 to November 2026, where did cells that were open water, or mixed water and structures, in
autumn 2025 become land-like surface in Sentinel-2, how large is that footprint (approximately), and how much of it overlaps the
radar change from session 1 (`redo/results/clearing/flagged_final_cells.csv`)?

## 2. Inputs (U07)
- Sentinel-2 L2A, tile T31NEH, saved byte ranges (`mk_data/s2/raw`, hashes in `hashes/hashes_s2.csv`, all `match` in
  `redo/results/reuse_manifest.csv` re-run at the start of this session), window E 541520 to 545790, N 715270 to 720280 (427 x 501
  cells of 10 m, EPSG:32631). Bands: green B03 (10 m native), SWIR B11 (20 m native, resampled to the 10 m grid by `mk/cog.py`),
  SCL (20 m). Reflectance = DN x 0.0001 - 0.1 (scale and offset from the saved catalogue; DN 0 = no data).
  MNDWI = (green - SWIR) / (green + SWIR). The effective detail of MNDWI is therefore about 20 m, not 10 m.
- Sentinel-1 gamma0 VV (the files used in session 1: `mk_data/s1`, `s1_ext`, `s1_redo`, all hash-checked by `redo/rdio.py`). Used only
  as a supporting check, never to define the footprint (section 7).
- Session 1's frozen result `redo/results/clearing/`: `flagged_final_cells.csv` (cells flagged in the last composite,
  2026-09-27 to 2026-11-02, against a baseline 2025-10-07 to 2025-10-31; threshold 3 dB, groups of 9 cells), including its column
  `first_period_flagged`. Its limits carry over: 3-pass composites (20 to 37 days), about 30 m detail, recall about half for
  50 m patches, a weak optical check (two labellers, kappa 0.20), and an analysis box that was its own choice.
- Ground evidence (R01) and interviews (R31): none used. A list of what exists is made after the result (section 10).

## 3. Areas (fixed before measuring; cells (col, row), row 0 at the north edge, as in session 1)
- **Reclamation analysis box (AOI-R):** cols 100 to 329, rows 100 to 359 (E 542520 to 544820, N 716680 to 719280). It holds session
  1's box (cols 130 to 249, rows 165 to 309) with at least 30 cells of margin and extends over the lagoon on both sides of the
  Third Mainland Bridge, because fill could be on either side. It is an analysis box, not a legal or community boundary. The whole
  window is the screening domain; results outside AOI-R are reported separately.
- **Stable control water:** cols 345 to 419, rows 20 to 469, open lagoon east of the bridge. Assumption (not verified): no fill or
  dredging there from 2023 to 2026. If something did happen there it shows as a false detection and makes accuracy look worse.
- **Stable control land (source of land pixel values for the synthetic test only):** session 1's mainland boxes A (cols 0 to 99,
  rows 100 to 329) and B (cols 0 to 109, rows 360 to 479).

## 4. Definitions (U09: the rule for what counts, counted by code)
**Usable date.** An S2 item with green, SWIR and SCL saved, where at least 50% of AOI-R cells are SCL-clear (not classes 0, 1, 3, 8,
9, 10), and whose median MNDWI over clear control-water cells is within 3 robust standard deviations (1.4826 x MAD) of the median of
those medians over all cloud-passing dates of 2023-12 to 2026-11 (a haze and sun-glint guard: haze lifts SWIR and shifts the water
reference). Every excluded date is counted per month with the reason. Cells that are not SCL-clear on a date are missing on that
date only.

**Baseline.** Per cell, the median MNDWI over usable dates in the 3-month baseline window of the family; the cell needs at least 2
valid values. Target baseline window: 2025-09-01 to 2025-11-30. Session 1's baseline (radar, to 2025-10-31) is not reused: the optical
baseline is later because usable optical dates are sparse (wet season), so the 2 months of S2 before December 2025 are needed.
Consequence: land made before 2025-12-01 would be in the baseline and missed (disclosed). Demolition is reported in the press as
starting late December 2025; that report was not used to choose the window beyond keeping demolition inside the "after" period.

**After.** Month m (December 2025 to November 2026; November 2026 holds data to 2026-11-20 only). The footprint at the end of month
m uses the last up-to-3 usable dates in the after period up to the end of month m. It needs at least 2 usable after dates.
Each month the table states the dates used and the age in days of the newest date (R04, R06). A month with no new usable date
is marked "no new usable date" and carries its footprint forward.

**Land-like:** MNDWI < `T` on a date. **Reclaimed cell** at month m: (a) land-like in at least 2 of the last up-to-3 usable after
dates and on the newest; (b) baseline MNDWI minus the median MNDWI of those dates >= `DROP_M` (it became less water-like by a real
margin, not just land-like); (c) it belongs to an 8-connected group of at least `MIN_CELLS` such cells. The map is cumulative against
the baseline, not a sum of steps; a cell can drop out again and the report counts how many did.

**Origin classes** (reporting only): "open water before" = baseline MNDWI >= `T`; "mixed before" = baseline MNDWI < `T` (stilted
houses over water and similar mixed cells).

**What the change means:** a lasting loss of water-like signal in green and SWIR. Sand fill is one cause. Others: a tide or turbidity
change, floating or moored objects, a barge, vegetation or algal mats, cloud shadow missed by SCL, and structures built over water.
Wet fresh fill can keep a water-like SWIR and be missed. Wording will say "consistent with reclaimed land", never "reclaimed".

## 5. Threshold choice and accuracy (R17 to R19, R21; U10)
Pair families (S2 coverage is continuous only from 2023-12 on, so the families are 3-month baselines followed by 12 monthly steps):

| Family | Baseline window | Monthly steps | Role |
|---|---|---|---|
| V1 | 2023-12 to 2024-02 | 2024-03 to 2025-02 | validation |
| V2 | 2024-03 to 2024-05 | 2024-06 to 2025-05 | validation |
| H1 | 2024-06 to 2024-08 | 2024-09 to 2025-08 | held out |
| H2 | 2024-09 to 2024-11 | 2024-12 to 2025-11 | held out |
| T  | 2025-09 to 2025-11 | 2025-12 to 2026-11 | target |

The families overlap each other in their after periods and share the same control cells, so held-out is only partly independent (stated limit).
Two answer keys with known truth, in the controls:
1. **Null:** nothing injected; every control-water cell flagged is a false detection. Reported per month and as the maximum over the 12 months.
2. **Synthetic reclamation:** square blocks of 3, 5 and 8 cells on a side (12 of each, fixed seed, at least 4 cells apart) in control
   water. From the start of the 4th month of the family, in every usable item the block cells are changed: "full" = green and SWIR
   (reflectance) replaced by those of a random clear control-land cell of the same scene; "partial" = 50/50 mix of the water value and
   such a land value; "from mixed" = baseline dates mixed 50/50 and later dates full land (simulates stilted settlement turned into
   fill). A miss is an injected cell not flagged at the last month-end; a block counts as found if at least half its cells are
   flagged; delay = months from onset to the first month-end at which it is found.

Grid: `T` in {0.00, 0.05, 0.10, 0.15, 0.20}; `DROP_M` in {0.10, 0.20, 0.30}; `MIN_CELLS` in {4, 9, 25}. Persistence (2 of the last 3) is fixed by design, not tuned.

**Recall or precision (R18): precision is favoured**, for the same reason as in session 1: the output will be quoted as an area in a
rights case, so an overstated footprint is the costlier error; the area is a lower bound with misses disclosed. Rule: among grid
points whose maximum monthly false-detection rate on the validation null runs is at most 0.5% of control-water cells, take the
highest mean cell recall on validation 5-cell "full" blocks; ties go to the larger `DROP_M`, then the larger `MIN_CELLS`, then the lower `T`.
If none meets 0.5%, the smallest rate wins and this is stated. The rule is not changed after seeing results. The held-out results
(null rate, recall by block size and type, block detection, delay) are reported beside the validation figures and never used to choose.

## 6. Overlap with session 1 (U09)
Session 1 map used: `flagged_final_cells.csv`, i.e. the cumulative flagged cells against the 2025-10 radar baseline at the last
composite (2026-09-27 to 2026-11-02), not a per-period map. Reported for each month-end footprint and the final one: cells and
area of the intersection, share of the footprint inside flagged cells, share of flagged cells inside the footprint, within AOI-R and
in the window; the same for flagged cells within 1 and 3 cells (10 and 30 m) of the footprint; the footprint by origin class; and
a context figure: the median and 2.5 to 97.5 percentile of the intersection when the footprint is shifted by random offsets
(fixed seed, 200 shifts of up to 60 cells, kept inside the window) over the same flagged map, to show how much overlap arises
from being in the same neighbourhood. The order in time compares `first_period_flagged` (end date of that radar composite) with
the month the cell first entered the footprint; both are ranges, so the comparison is stated as "earlier", "same period" or
"later" only at the level the dates support. Session 1's map has its own errors (false and missed detections); overlap is not
corrected for them.

## 7. Sentinel-1 supporting check (descriptive; not used to choose anything)
Baseline S1 = mean linear VV over passes 2025-09-01 to 2025-11-30 (3 x 3 box, dB); final S1 = passes 2026-09-01 to 2026-11-02. A cell
"changed in S1" if |final - baseline| >= 3 x the standard deviation of that difference over control-water cells. Reported: the share
of footprint cells that changed in S1 against the share among other baseline-water cells of AOI-R. Direction is not required (fill
over water raises VV; fill over a settlement may lower it). The S1A to S1D change in July 2026 applies (session 1 checked levels).

## 8. Labelling (R10 to R14)
A random sample (fixed seed, at least 8 cells apart) of 30 cells flagged in the final footprint inside AOI-R and 30 unflagged
cells that were baseline water in AOI-R. Blind chips (flag status hidden): S2 false colour before (the clearest usable baseline
date) and after (the clearest usable date of the last 6 weeks), with dates. Labels: L = land-like now, water before; W = still water;
U = unclear. I label first; a sheet is left for the user as second labeller, with protection against overwriting the user's labels as
in session 1. Labels are not used to choose thresholds. The chips are 10 m SWIR/green false colour, a weak reference (haze, 20 m SWIR).

## 9. Inherited choices (disclosed; RULESET_v2 section 4)

| Choice | Kept? | Why |
|---|---|---|
| S2 download window 2019-12 to 2026-11-20, tile T31NEH, one item kept per date, stage 2 only for dates with at least 1% clear window | kept | every date with any clear area exists; a new download would add none |
| Only green, SWIR, SCL for most dates | kept | no NIR, so no NDVI and no true colour; MNDWI is the water test |
| Public AWS Earth Search copy, no login | kept | no change of source |
| S2 reflectance offset | **applied** (-0.1) | the earlier picture code used raw DN; MNDWI needs reflectance |
| S1 GAMMA0_TERRAIN, COPERNICUS_30, no speckle filter | kept as in session 1 | same reasons; S1 is only a supporting check here |
| S1 window to 2026-11-02 incl. S1D from July 2026 | kept | as session 1 |

## 10. Expected result (U01), stated before measuring (guesses, not known results)
- A footprint of land-like cells that were water or mixed, appearing mostly on the settlement-lagoon edge, growing from December
  2025 on; almost nothing in control water (at or below the chosen rate).
- Total in AOI-R at November 2026: order of 1 to 50 ha. Below 0.5 ha or above 150 ha I treat as a red flag for the method and look for
  a fault before reporting.
- Overlap with session 1's flagged cells: partial. I expect less than half of the flagged area to lie inside the footprint and most
  of the footprint to lie within a few cells of flagged cells, with some in water not flagged by radar.
- Months with no usable date will be common (wet season); expect 2 to 6 of the 12 months to have no new usable date.
- The test `redo/test_reclamation.py` passes on the correct code and fails on at least five deliberately wrong versions (wrong sign,
  no baseline condition, no minimum group size, no persistence, reflectance offset ignored).
- Ground evidence: a list of public photos and video of the filling, after the result, from searches logged by hand; none viewed
  unless the tool can show them.

## 11. Limits stated in advance (R06, R22)
MNDWI at about 20 m detail; usable optical dates sparse in the wet season, so footprints are dated by the last usable dates, not by
the month; tide and turbidity effects; synthetic blocks are sharper than real fill and are drawn from mainland land values, not sand;
controls assumed stable; baseline ends 2025-11-30; no ground photographs or interviews (R01, R31); a single analyst (me) plus the
user's check; session 1's map is itself uncertain; S1 used only as a check.

## 12. Amendment A1 (written before any footprint or accuracy result existed)
The first run of `redo/calibrate_reclaim.py` stopped with an error (an empty land-pixel pool on one date) before any footprint, null
rate or recall was computed. It had already written `usable_dates.csv`, and a diagnostic of per-date levels of the control areas
(not change maps) showed that the water level of MNDWI is not stable across dates: the median over control water ranges from about
0.03 to 0.79 between dates (turbidity, haze, glint), the land-minus-water gap has a median of 0.65 (5th to 95th percentile 0.40
to 1.05), and within one date the water spread is small (median standard deviation 0.04). A fixed MNDWI threshold (sections 4 and 5)
would call water "land" on dates with a low water level. Changes, all made before the target footprint was computed:
1. **Relative index.** On every date the index is MNDWI minus the median MNDWI over clear control-water cells of that date (so open
   water is near 0 and land is negative). Everything in sections 4 to 7 uses this index. The assumption that control water is stable
   water, with no fill, applies to the normalisation too. Variation of the water level inside AOI-R on one date is not corrected.
2. **Land-like** is a relative index below `T`, with `T` in {-0.15, -0.25, -0.35, -0.45, -0.55} (replacing the grid of 0.00 to 0.20).
   `DROP_M` in {0.10, 0.20, 0.30} and `MIN_CELLS` in {4, 9, 25} are unchanged, and so are the selection rule and the 0.5% ceiling.
   Origin classes: "open water before" = baseline relative index >= `T`; "mixed before" = below `T`.
3. **Usable date.** The haze and glint guard on the control-water median is dropped (the normalisation takes its place; with a
   robust standard deviation of 0.23 it excluded no date). A date also needs at least 2000 clear control-water cells (the reference).
   The 50% clear-share rule for AOI-R stays.
4. **Answer key.** A date with fewer than 500 clear control-land cells (no pool of land values to draw from) is left out of all
   answer-key runs (null and synthetic); the dates are listed in the output.
The grid values in 2 were chosen after seeing the water-land gap above, so they are informed by the data (not by any change result).

## 13. Amendment A2 (written AFTER the first target run and a stable-land null; disclosed as such)
What happened: after A1 the calibration chose `T` = -0.15, `DROP_M` = 0.20, `MIN_CELLS` = 25 and the first target run gave, in the last month
(2026-11), 115 cells (about 1 ha) in AOI-R, all of the class "mixed before" (baseline already land-like) and none of the class "open water
before"; 644 more cells lay outside AOI-R. A check of the answer key's own coverage showed that only water controls had been tested. A
stable-land null (boxes A and B, real data, nothing injected) at the selected point flagged, in the worst month-end, 97% of control land
cells (validation families) and 45% (held-out families). So a decline of the relative index over cells that were already land-like is
not a reliable change signal here (season, moisture and reference shifts), and the "mixed before" class of section 4 cannot be trusted.
Changes (all before the result is frozen; the first-run numbers are kept in the report as the pre-amendment result):
1. **Headline footprint = cells that were open water before only** (baseline relative index >= `T`). "Mixed before" cells that meet the rest
   of the rule are reported separately, labelled "land-like decline, not a reclamation measure", with their stable-land false-detection rate.
   The pre-registered synthetic "from mixed" test is kept and its result reported; with this change its recall is zero by construction.
2. The answer key is re-run with this rule (null water, synthetic blocks, stable-land null for both origin rules). The selection rule of
   section 5 is unchanged and applied again; its result is whatever it gives.
3. **Added descriptive check (no threshold, not part of the footprint):** the median relative index in Sentinel-2, and the median VV in
   Sentinel-1, over session 1's flagged cells, over control water and over control land, per usable date or pass, so the reader can see
   whether the cleared area looks more like water or like land over time.
4. Added to the month table: flagged control-water and control-land cells per month in the target period.
Consequence for the question: the cleared area was built (stilted houses over water), so it was mostly not "open water before" in the optical
index; an open-water-to-land rule can overlap it only at the edges. This is a limit of the definition, stated in the report, not a result.

## 14. Amendment A3 (labels; written after the first target run, before labelling)
The headline footprint in AOI-R is empty, so the pre-registered sample of 30 flagged footprint cells cannot be drawn. The label sample (section 8) becomes:
30 random cells flagged by session 1 in AOI-R, and 30 random cells that were open water in the baseline (index >= T) in AOI-R, same seed rule, 8 cells apart,
blind chips as in section 8. Labels for the centre of the after chip: L = land, bare ground, fill or structures; W = water; U = unclear. This checks the
"looks like water now" reading of the cleared cells and looks for missed land-like patches among former open water. The sample is not used to choose anything.

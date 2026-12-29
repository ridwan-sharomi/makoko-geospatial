# Pre-registration: clearing measurement (session 1, branch `redo-clearing`)

Written and committed before any measurement of the target period (Nov 2025 to Nov 2026). Rules: R04, R16, R17, R18,
R21, U01, U07 to U11. The session is blind to the quarantine list (RULESET_v2.md section 2): no old result, threshold,
number or measurement code was opened (log in `redo/CHECKS_REDO1.md`).

What was looked at before this file was written (so a reader can judge what the design could have been tuned to):
the raw S1 and S2 rasters (a quick-look of a late-2025 composite and one S2 picture), the OSM responses, the S1 catalogue
listing, and the Otsu split of the baseline composite (one number, computed by code). No change map, no cleared area and no
threshold on `DROP` or `MIN_CELLS` had been computed.

## 1. Question
Where, and between which image dates, did built-up cells in the Makoko waterfront area lose their radar signature between
November 2025 and November 2026, how large is that area (approximately), and how far from the OSM power line does it reach?

## 2. Inputs (U07)
- Sentinel-1 gamma0 VV/VH/dataMask, 10 m, EPSG:32631, window E 541520 to 545790, N 715270 to 720280 (427 x 501 cells),
  relative orbit 1, ascending, one pass per 12 days. Existing files: `mk_data/s1` (12 scenes, 2025-11-12 to 2026-03-24) and
  `mk_data/s1_ext` (146 scenes, 2020-12-08 to 2025-10-31), all re-hashed (`redo/results/reuse_manifest.csv`, all `match`).
  New files for 2026-04-05 to 2026-11-02 in `mk_data/s1_redo/` (16 passes: 8 by S1A to 2026-06-28, 8 by S1D from 2026-07-05;
  hashes in `hashes/hashes_s1_redo.csv`). `mk_data/` is git-ignored; its location and file hashes are recorded in
  `redo/DATA_LOCATION.md` and the hash registers in `hashes/`.
- Sentinel-2 L2A (green B03, SWIR B11, scene classification), 10 m window rebuilt from saved byte ranges (`mk/cog.py`), only for
  labelling, map pictures and one supporting check. Red/NIR/blue exist for 12 items only, so no true-colour pictures: pictures are
  SWIR/green false colour.
- OpenStreetMap through Overpass, fresh queries on 2026-11-22: power lines and towers (`mk_data/osm_redo/overpass_power.json`)
  and features named Makoko (`overpass_makoko.json`). Hashes in `hashes/hashes_osm_redo.csv`. OSM has a "Makoko" place point
  but no boundary polygon, so the community boundary below is my own choice, not an official one.

## 3. Areas (fixed before measuring)
Grid cells are addressed (col, row) with row 0 at the north edge; cell (c, r) covers E 541520 + 10c to +10c+10 and
N 720280 - 10r - 10 to - 10r.
- **AOI (Makoko waterfront area):** cols 130 to 249, rows 165 to 309 (E 542820 to 544020, N 717180 to 718630). Drawn by eye on a
  November 2025 S2 picture and an S1 composite so as to hold the textured stilted settlement between the mainland and the
  lagoon, with margin. It is an analysis box, not a legal or community boundary.
- **Screening domain:** the whole window. Results elsewhere in the window are reported separately from the AOI.
- **Stable control areas** (used only for accuracy, never counted as clearing): box A cols 0 to 99, rows 100 to 329;
  box B cols 0 to 109, rows 360 to 479. Dense mainland built-up, 300 m or more from the AOI. Assumption: no wholesale clearing
  there in 2021 to 2026; this is not verified and small clearings there would show up as false detections (which would make the
  false-detection rate look worse, not better).
- **Power-line corridor:** the OSM `power=line` ways in the saved response, in EPSG:32631. The corridor width is unknown;
  the report gives each cleared cell's distance to the line and the distance beyond assumed half-widths of 10, 20 and 30 m.
  No width is asserted as the legal servitude.

## 4. Method (U09: the rule for what counts, counted by code)
- Composite = mean of linear VV power over 3 consecutive scenes (about 36 days), then a 3 x 3 box mean, then dB. Cells with any
  scene data mask 0 in the composite, or whose 3 x 3 neighbourhood is not fully valid, are excluded (R20, the blank-cell rule).
  Exact zeros over calm water are floored at -40 dB. VV only (VH is not used for the decision).
- Effective resolution after averaging is about 30 m: areas are counts of 10 m cells but cannot resolve single houses.
- **Baseline ("before")** = the last 3 scenes on or before 31 Oct of the base year (for the target: 2025-10-07, 2025-10-19,
  2025-10-31).
- **After composites** = consecutive groups of 3 scenes from the first scene after the baseline, to the last scene
  available; a final group shorter than 3 is merged into the previous one. Each (baseline, after composite) is one pair, and
  both date ranges are printed with it (R04, R05).
- **Built-up before:** baseline dB >= `T_BUILT`, the Otsu split of the baseline dB histogram of the whole window (computed by
  code per baseline).
- **Cleared cell:** built-up before, after dB <= before dB - `DROP`, after dB < `T_BUILT`, and part of an 8-connected group of at
  least `MIN_CELLS` such cells.
- The change seen is the loss of a strong radar return. Demolition, sand fill, flooding, a tide or wind change, and construction
  of a smooth surface are not told apart. Wording will say "consistent with clearing", not "demolished".
- **Periods:** each after composite is a period; the map series shows the cumulative cleared cells against the baseline for each,
  and the whole span baseline vs the last composite. "Cumulative" is a fresh pair against the baseline, not a sum of steps, so a
  cell can drop out again (regrowth, new fill); the report states how many cells did.

## 5. Choice of threshold and its accuracy (R17, R18, R19, R21; U10)
- Pair families: the same rule applied to base years 2021, 2022, 2023, 2024 (baseline = last 3 scenes to 31 Oct of that year,
  after composites run to the next October). Base years **2021 and 2022 = validation set**; **2023 and 2024 = held-out test
  set**; 2025 is the target.
- Two answer keys, both with known truth, in the stable control areas:
  1. *Null pairs:* nothing is injected; every cell flagged in a control box is a false detection.
  2. *Synthetic clearing:* square blocks of 3, 5 and 8 cells on a side are placed with a fixed seed at random positions inside the
     control boxes where the baseline is built-up. In the after scenes (before compositing) the block cells are replaced by the
     values of randomly drawn water cells of the same scene ("full" clearing) in one run, and multiplied by 0.25 (-6 dB, "partial")
     in another. A missed detection is an injected cell not flagged. Block recall counts a block as found if at least half its
     cells are flagged.
- Grid: `DROP` in {3, 4, 5, 6, 8} dB, `MIN_CELLS` in {1, 4, 9}.
- **Recall or precision (R18):** precision is favoured. The output will be quoted as an area in a rights case, so an overstated
  area is the costlier error and the figure is reported as a lower bound with misses disclosed (R19). Rule: among grid points
  whose false-detection rate on the validation null pairs is at most 1% of built-up control cells, take the highest recall on
  validation 5-cell "full" blocks; ties go to the larger `DROP`, then the larger `MIN_CELLS`. If no grid point meets 1%, the
  smallest false-detection rate wins and this is stated. The rule is not changed after seeing results.
- Reported on the held-out set (never used to choose): false-detection rate on null pairs, recall by block size and type,
  block detection, and also the validation figures beside them.
- **Real-world check (R10 to R14):** a random sample (fixed seed) of cells flagged in the target result and of unflagged built-up
  cells in the AOI is labelled by me against S2 before/after pictures, with a sheet left for the user as second labeller.
  S2 at 10 m is a weak reference (same resolution as S1) and the labels are mine until the user's sheet is back. The labels are
  not used to choose the threshold.

## 6. Acquisition choices inherited from earlier downloads (disclosed; RULESET_v2 section 4)
| Choice | Kept? | Why |
|---|---|---|
| S1 backscatter `GAMMA0_TERRAIN` | kept | the 158 existing scenes and the new ones must share a radiometry; changing it would mean re-downloading everything. Tower and house returns are not terrain-flattening problems here (flat delta). |
| DEM `COPERNICUS_30` | kept | same reason; the site is a flat coast so DEM error is small, but this is not tested. |
| No speckle filter | kept | the temporal mean of 3 scenes and a 3 x 3 box do the averaging, in my own code, so the amount is stated and tested. |
| Download window S1 2020-12 to 2026-03-24 | extended | gap 2026-03-25 to 2026-11-22 downloaded for this session; the target needs it. Earlier than 2020-12 not available in the archive, S2 2019-12 onward is read as is. |
| IW, VV+VH, ascending, relative orbit 1, 10 m grid | kept | one geometry only, so comparisons are like with like. Descending passes are not used. |
| Platform | **changed** | S1A has no pass over the site after 2026-06-28 in the CDSE catalogue; S1D (same relative orbit, ascending) is used from 2026-07-05. A systematic S1A to S1D offset is checked on the control areas (CHECKS) and any offset is reported. |
| Sentinel-2 | kept | all saved items; only green, SWIR and SCL exist for most. |

## 7. Expected result (U01), stated before measuring
These are guesses, not known results.
- Cleared cells should appear mainly inside the AOI along the waterfront side, in contiguous groups, rising from the first to the
  last period; in stable control areas almost none (at or below the chosen false-detection rate).
- Total cleared area inside the AOI between the baseline and the last composite: order of one to a few tens of hectares.
  If the result is below 1 ha or above 100 ha I will treat it as a red flag for the method, not a finding, and look for a
  fault before reporting.
- Detections should reach some distance beyond the power line toward the settlement interior; the direction is unknown to me.
- The answer-key test (`redo/test_clearing.py`) must pass on correct code and fail on at least three deliberately wrong versions
  (wrong sign of the change, no built-up condition, no minimum group size).

## 8. Limits stated in advance (R06, R22)
One orbit, one polarity decision, 10 m cells and about 30 m effective resolution, a 36-day composite (so dates are ranges, not
days: R06), a gap of 36 days in August to September 2026, a sensor change in July 2026, no ground photographs or interviews
(R01, R31) from me, a single analyst (me) plus the user's check, controls assumed stable.

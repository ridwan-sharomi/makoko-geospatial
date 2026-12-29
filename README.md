# Makoko: satellite evidence of clearing and reclamation (Sentinel-1 / Sentinel-2)

Code, pre-registrations, decision and check logs, hash registers and frozen results for the paper:

> Sharomi, R. (2026). *Satellite evidence for forced-eviction litigation: a verification-first
> Sentinel-1/Sentinel-2 case study of Makoko, Lagos.* Preprint.

## Findings (read from the frozen results)
- About **19.5 ha** (1,945 ten-metre cells) of Sentinel-1 radar change consistent with loss of built-up
  surfaces in the analysis box, baseline October 2025 to the composite 2026-09-27 to
  2026-11-02 (`redo/results/clearing/summary.json`).
- The same rule on 39 composites from 4 earlier years flagged at most
  2.8% of built-up cells in the box, against
  14.4% in the latest composite (post hoc;
  `redo/results/clearing_posthoc/placebo.csv`).
- The area is not settled. An earlier round of the project gave 37.7 ha under a
  different rule, and the author's optical labels imply about 37 ha.
- Flagging does not stop at 30 m from the mapped OpenStreetMap power line; rates by distance are in
  `redo/results/clearing_posthoc/distance.csv`.
- Held-out false-detection rate 0.23%; held-out recall on synthetic 50 m
  clearings 49%: the area is closer to a lower bound.
- The Sentinel-2 reclamation screen, amended after its first target run, flagged no cells in its analysis box. It cannot
  see fill where houses stood over water.
- Agreement between two optical labellers: Cohen's kappa 0.20 (clearing) and
  0.55 (reclamation).

These are measurements of radar and optical change with stated error rates. They do not show who acted, single
houses, or exact dates, and the analysis boxes are not legal or community boundaries.

## Layout
| Path | What |
|---|---|
| `redo/RULESET_v2.md` | Working rules, quarantine list, reuse rule, freeze protocol |
| `redo/PREREG_CLEARING.md`, `redo/PREREG_RECLAMATION.md` | Rules written before the target images were downloaded, with dated amendments. The commits that show the order are in the author's project history, which is not in this repository, so the order cannot be checked from here |
| `redo/DECISIONS_REDO1.md`, `redo/DECISIONS_REDO2.md` | Every choice with its options |
| `redo/CHECKS_REDO1.md`, `redo/CHECKS_REDO2.md` | What each check covers and does not |
| `redo/compliance_clearing.csv`, `redo/compliance_reclamation.csv` | One row per rule: met, not applicable, or not met with a reason |
| `redo/*.py` | Download, measurement, calibration, labelling, figures, tests, three-run checks |
| `redo/results/clearing/`, `redo/results/reclamation/` | Frozen outputs, GeoJSON polygons, maps, labelling sheets |
| `redo/posthoc_*.py`, `redo/results/clearing_posthoc/` | Analyses added after the result was known; they read the frozen files and change none (`posthoc_context.py` also needs the project's git history) |
| `hashes/` | SHA-256 of every raw satellite and OpenStreetMap input, taken on arrival |
| `osint_rules/inputs/` | Rule register with the source passage for each practice rule |
| `mk/` | Shared helpers: request logging (`netlog.py`), cloud-optimised GeoTIFF reading (`cog.py`) |

## Corrections to the frozen files
The frozen files are left as they were written, so two statements in them are wrong.

- `redo/results/clearing/clearing_report.html` says about 28.5 ha lies "outside the control areas". That figure
  covers the whole window and includes 124 cells flagged inside the control boxes. Without them it is about
  27.45 ha. Outside the analysis box the rule flags as many cells in earlier years, so the whole-window
  area should not be read as clearance.
- `redo/PREREG_CLEARING.md` and `redo/GROUND_EVIDENCE_R01.md` give each composite as about 36 days. The spans run from
  20 to 37 days (`redo/results/clearing/pairs_periods.csv`).

## Reproduce
Python 3.14.5; packages in `requirements.txt`.

```
pip install -r requirements.txt
python -I redo/test_clearing.py          # answer-key tests (no imagery needed)
python -I redo/test_reclamation.py
```

To rerun the measurements, obtain the raw inputs and point `MK_DATA_ROOT` at them:

1. **Sentinel-1** IW GRD gamma-nought (terrain-flattened, COPERNICUS_30 DEM, no speckle filter, VV+VH, 10 m,
   EPSG:32631, ascending relative orbit 1) from the Copernicus Data Space Ecosystem. `redo/download_s1_redo.py`
   downloads the 2026 passes and asks for your own CDSE login in the terminal; it stores nothing. File names and
   SHA-256 of all 174 passes are in `hashes/hashes_s1*.csv`; the loaders refuse any file whose hash differs.
2. **Sentinel-2** Level-2A B03, B11 and SCL from the public cloud archive (no login); dates and tiles used are in
   `redo/results/reclamation/usable_dates.csv`, byte-range hashes in `hashes/hashes_s2.csv`.
3. **OpenStreetMap** power lines and the Makoko place point: `redo/osm_power.py`, `redo/osm_makoko.py`
   (Overpass API; responses hashed in `hashes/hashes_osm_redo.csv`).

Then run `python -I redo/run_all.py` (clearing), `python -I redo/run_all_reclaim.py` (reclamation) and
`python -I redo/three_runs.py` / `python -I redo/three_runs_reclaim.py` (three identical runs).
`redo/reuse_check.py DATA_ROOT` re-hashes a data folder against the registers.

Every outbound request in the original run went through `mk/netlog.py` and was logged.

## Notes on this copy
- Legal sources and quotation checking from the same project are not part of this repository.
- `redo/reuse_check.py` here skips hash registers that are not included (legal and OSINT downloads); its frozen
  output `redo/results/reuse_manifest.csv` is filtered to satellite rows. These are the only changes from the
  project files; `MANIFEST.sha256` lists every file.
- The manuscripts and the scripts that build them are not here: their footnote check reads source PDFs that may not be
  redistributed.
- Some scripts and logs keep the author's own folder path (`C:/makoko_distance`). `redo/measure.py` reads the
  OpenStreetMap power-line file from that path, not from `MK_DATA_ROOT`, and `redo/osm_*.py` write to it. Change the
  path in those scripts before a rerun.
- `redo/RULESET_v2.md` and the logs mention project files that are not included.

## Use of AI
The code was written and run by an AI assistant (Claude, Anthropic) under the author's written rules; the assistant
proposed the change rule, the analysis box and the thresholds. The author set the working rules, acted as second labeller and checked the outputs. It has not been reviewed by an independent
remote-sensing expert.

## Licence
Code: MIT (`LICENSE`). Results, maps and documentation: CC BY 4.0 (`LICENSE-DATA.md`).
Contains modified Copernicus Sentinel data (2020-2026). OpenStreetMap data (c) OpenStreetMap contributors, ODbL.

## Cite
See `CITATION.cff`.

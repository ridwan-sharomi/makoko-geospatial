# Checks, session 1 (clearing): what each check does and does not cover

## Blindness limit and the list of files opened (RULESET_v2 section 2)
Blinding rests on instruction and this log; the main checkout stays readable, so nothing technical enforces it.
Opened before the freeze commit (56201f6) (none is on the quarantine list): `redo/RULESET_v2.md`, `C:/makoko_distance/CLAUDE.md`,
`redo/reuse_check.py`, `redo/compliance_template.csv`, `redo/results/reuse_manifest.csv` (first lines), `osint_rules/inputs/rules.csv`,
`osint_rules/inputs/user_rules.csv`, `mk/netlog.py`, `mk/download_s1_ext.py`, `mk/download_s1.py`, `mk/search_s1.py`, `mk/cog.py`,
`mk/s2data.py`, `.gitignore`, the register CSVs (`hashes/hashes_s1.csv`, `hashes_s1_ext.csv`, `hashes_s2.csv`, first lines), and data
rasters and OSM/S2 files by absolute path. A directory listing of the repo root showed the names of quarantined files; none
was opened. I imported `mk.netlog` and `mk.cog` only; `mk/download_s1.py` and `mk/s2data.py` import `mk/config.py` (thresholds) and I did
not import them. Web search results (press) were read after the result was computed. Not opened: `results/`, `makoko_report.html`, `legal_memo.*`, `DECISIONS.md`,
`CHECKS.md`, `legal/` files, `00_admin/claude_s7_history.md`, `mk/radar.py`, `controls.py`, `reclaim.py`, `bridge2024.py`, `sensitivity.py`,
`answer_key.py`, `config.py`, `lg/memo.py`, `lg/answer_key.py`, memory project-state files, earlier transcripts. The memory index
(MEMORY.md) was loaded into context automatically at session start; its one-line pointers were not followed.

| # | Check | Does | Does not |
|---|---|---|---|
| C1 | `reuse_check.py` over all registers | every old S1/S2/OSINT file hashes to its register row | says nothing about whether the content is right |
| C2 | Loader hash refusal (`rdio.s1_scenes`) | stops the run if any S1 file differs from its hash, including the 16 new ones | does not check S2 hashes at read time (C1 does) |
| C3 | Download check | every new response is 427 x 501 x 3, float32, EPSG:32631, hashed on arrival | does not compare against another source |
| C4 | `redo/test_clearing.py` | answer key on synthetic scenes with speckle: passes on `clearing.cleared`, fails on wrong sign, no built-up condition, no minimum group size; also grouping and data-mask rules | synthetic scenes are idealised; real tides, wind and vegetation are not in it |
| C5 | `calibrate.py` null and synthetic pairs, four base years | false detections on control areas, recall by block size, validation vs held-out | no real demolition outlines; controls assumed stable; injected clearing is replacement by water pixels or -6 dB, simpler than real rubble |
| C6 | Control cells on the target pairs | false-detection rate in the real period (0 to 0.5% of built-up control cells; rises in periods 7 to 9) | cannot see false detections inside the AOI |
| C7 | S1A to S1D level check (`control_level.csv`) | control and lagoon mean dB per period show no large step at the changeover | cannot rule out a small offset; no overlap pass of both satellites |
| C8 | Optical label check (69 cells, one labeller) | about 79% of 29 flagged cells labelled consistent with clearing | weak reference (10 m, false colour, haze); my loose rule also marked half of the unflagged clear cells G; only one labeller; the user's sheet is pending |
| C9 | Persistence (descriptive) | most of the final cells were flagged in 5 or more periods | not an accuracy measure |
| C10 | Three identical runs (`three_runs.py`) | every result file, map and the report have equal hashes in 3 runs | does not prove correctness, only determinism |
| C11 | Fresh-subagent wording cross-check | an independent reader checked the report text against R04, R05, R06, R17 to R24, R27 (see DECISIONS, wording log below) | a language-model reviewer, not a lawyer |
| C12 | Window sanity check | the cleared area (about 19.5 ha in the AOI) is inside the 1 to 100 ha band written in the pre-registration | the band was a guess, not a known value |

## Not checked
No ground photographs or interviews; no second labeller yet; no comparison with any earlier result (quarantined until the freeze commit); no test of a lower DROP than 3 dB; no test of whether S2 haze creates false G labels.

## Opened after the freeze commit (only for `redo/comparison_clearing.md`)
`results/radar_main.json`, `results/controls.json`, `results/sensitivity.json`, `DECISIONS.md` lines 63 to 95, and a listing of `results/`.

## Addendum: user's hand check (after the freeze; frozen files unchanged)
The user filled all 69 labels in `labels/label_sheet.csv`. `redo/label_user_check.py` writes `labels/user_check.json`. Agreement with my labels: 32 of 69 (46%), Cohen's kappa 0.20 (weak). Mostly my "unclear" cells, which the user called S (17 of 20); where both gave G or S, they agreed on 32 of 46 (70%), with 11 cells I called G that the user called S. The user's labels: of 29 flagged cells, 19 G, 8 S, 2 U (70% G of the 27 decided, against my 79%); of 40 unflagged cells, 8 G, 31 S, 1 U (about 21% G of the 39 decided, against my 50%). So the unflagged "G" rate, which in my labels hinted at many misses, is much lower in the user's labels. Two labellers disagree enough that the optical check stays weak. The report text (frozen) still says the user's sheet is pending; this addendum supersedes that line. Compliance table updated: R10 and U29 now met; R11 still not met (no scoring against experts).

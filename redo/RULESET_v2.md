# Rule set v2: Makoko redo

Branch `redo-base` (cut from `osint-rules`). Three sessions follow, each cut from the previous one:
`redo-clearing` (session 1), `redo-reclamation` (session 2), `redo-legal` (session 3). Nothing is pushed,
merged or published. `_publish/` is not touched.

## 1. Active rules
- The 33 register rules in `osint_rules/inputs/rules.csv` (built into `RULEBOOK.html`).
- The 15 known user rules in `osint_rules/inputs/user_rules.csv`.
- Rule set v1 (old CLAUDE.md section 2) does not apply. Safety limits (CLAUDE.md section 3), repo map,
  tool traps and source access (sections 4 to 6) still apply.

## 2. Quarantine list
Until a session's freeze commit, it may not open any of:
- `results/`, `makoko_report.html`, `legal_memo.*`, `DECISIONS.md`, `CHECKS.md`,
  `legal/DECISIONS_LEGAL.md`, `legal/CHECKS_LEGAL.md`
- `legal/inputs/facts.csv`, `issues.csv`, `authorities.csv`, `benchmark.csv`
- `00_admin/claude_s7_history.md` (old CLAUDE.md section 7; untracked, excluded locally)
- memory "project state" files, earlier transcripts
- old measurement code: `mk/radar.py`, `mk/controls.py`, `mk/reclaim.py`, `mk/bridge2024.py`,
  `mk/sensitivity.py`, `mk/answer_key.py`, `mk/config.py` (thresholds), `lg/memo.py`, `lg/answer_key.py`

Limit: blinding is by instruction plus a logged list of opened files. The main checkout stays readable, so
nothing technically enforces it. Each session's CHECKS records this limit and lists the files it opened.

## 3. Reusable utilities
A session reads and tests each one before use: `mk/netlog.py`, `mk/download_s1_ext.py`, `mk/download_s2.py`,
`mk/cog.py`, `lg/fetch.py`, `lg/textio.py`, `lg/extract.py`, `lg/verify.py`, `osr/privacy.py`, `osr/verify.py`.

## 4. Reuse rule
- A raw file is used only if its SHA-256 still matches its register row. `redo/reuse_check.py` re-hashes
  every reusable file and writes `redo/results/reuse_manifest.csv` (file, register, match). Re-run it at the
  start of each session; use only rows marked `match`.
- Data stays in the main checkout (`C:/makoko_distance/mk_data`, `lg_data`, `osint_sources`) and is read by
  absolute path, unchanged. New downloads go to new folders (e.g. `mk_data/s1_redo/`).
- Inherited acquisition choices are disclosed, not adopted silently: S1 GAMMA0_TERRAIN, COPERNICUS_30 DEM,
  no speckle filter, the old download window (S1 2020-12 to 2026-03-24; S2 2019-12 to 2026-11-20), and the old
  legal source list. A session records for each one whether it keeps it and why.

## 5. Freeze protocol
1. Commit the method and the expected result (pre-registration).
2. Run, then commit the result: this is the freeze commit.
3. Only after that may the session open quarantined files, and only to write a separate comparison file.
4. A frozen result changes only for a proven error: a test that fails on the old code, a rebuild and a
   disclosure (known-error rule). The git log must show the result commit before any commit touching
   quarantined files.

## 6. Rule compliance table
Each session copies `redo/compliance_template.csv` and fills one row per rule: `met`, `not applicable` or
`not met`, with the reason or the evidence file. This covers R33 (publish all results).
Every session also keeps its own DECISIONS and CHECKS (what each check does and does not cover), runs three
identical runs (hashes equal), has the user's hand-check sheet ready, and has a fresh subagent cross-check
the wording (rule 36).

## 7. Session order and hand-off
Clearing (Nov 2025 to Nov 2026) -> reclamation footprint -> legal memo. Each session is blind until its own
result is committed, reports its freeze commit, and is checked before the next starts.

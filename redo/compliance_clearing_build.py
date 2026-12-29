"""Fills redo/compliance_template.csv into redo/compliance_clearing.csv (session 1). Run: python -I redo/compliance_clearing_build.py"""
import csv, sys
sys.stdout.reconfigure(encoding="utf-8")
R = "redo/results/clearing/"
S = {
"R01": ("not met", "No photo or video viewed, dated or geolocated; list of what exists in redo/GROUND_EVIDENCE_R01.md"),
"R02": ("met", "Report 'Inputs' and 'Read first': radar, optical, OSM, code; no ground evidence used"),
"R03": ("not applicable", "No lists of affected people used"),
"R04": ("met", f"{R}pairs_periods.csv and clearing_report.html: both date ranges for every pair"),
"R05": ("met", f"{R}maps/period_*.png: date written under each panel"),
"R06": ("met", "Report limits: composites are ~36-day ranges, 36-day gap Aug-Sep 2026, S1A to S1D change, optical dates stated"),
"R07": ("met", "Report names the analyst (Claude, AI assistant, for the user) and suppliers (Copernicus Sentinel-1/2, OpenStreetMap contributors)"),
"R08": ("not met", "Not done jointly with SERAC or any local organisation; the report says so"),
"R09": ("not met", "Reader's technical literacy not assessed; accuracy given in plain terms with its limits"),
"R10": ("met", "Two labellers: me and the user (hand check 2026-11-23); agreement in redo/results/clearing/labels/user_check.json (46%, kappa 0.20); labellers are not several independent experts"),
"R11": ("not met", "No scoring of labellers against peers or experts; agreement with the user will be computed by redo/label_stats.py when the sheet returns"),
"R12": ("met", "Stated: all labels are mine, no volunteers, no expert labels; label_stats.json"),
"R13": ("not met", "No second relabelling of a random subset by me"),
"R14": ("not applicable", "Threshold favours precision (D10), not recall"),
"R15": ("met", "Label U (unclear) exists and was used for 20 of 40 unflagged and 0 of 29 flagged cells"),
"R16": ("not met", "Pre-registered and answer-key tested, but the label task was not user-tested before use"),
"R17": ("met", f"{R}selection.json, grid_summary.csv: threshold on 2021-22, reported on held-out 2023-24"),
"R18": ("met", "Pre-registration section 5 and DECISIONS D10: precision favoured, why"),
"R19": ("met", "Report accuracy section: missed cells by block size and type"),
"R20": ("met", "Stated rule: cells with any scene data-mask 0 in the 3x3 neighbourhood are excluded (not an entropy rule)"),
"R21": ("met", "Accuracy tested before use (answer key, held-out years, controls, optical sample)"),
"R22": ("met", "Report 'Limits' and CHECKS 'Not checked'"),
"R23": ("met", "Hedged wording; 12 reviewer findings applied (DECISIONS wording log)"),
"R24": ("met", "Areas rounded to the nearest 0.5 ha, labelled about; cell counts given as counts"),
"R25": ("not met", "Only a short risk note in the report, no formal assessment"),
"R26": ("not applicable", "Nothing shared or published; kept in the repository"),
"R27": ("met", "Report limits: the map shows where a community was cleared and could be misused"),
"R28": ("not applicable", "No names collected or used"),
"R29": ("not met", "No authority's account sought"),
"R30": ("not applicable", "No authority material examined"),
"R31": ("not met", "No interviews; stated in GROUND_EVIDENCE_R01.md"),
"R32": ("not applicable", "No letters cited"),
"R33": ("met", "All results, including weak ones (label check, edge-of-grid threshold, low small-block recall) are in the report and result files"),
"U01": ("met", "redo/PREREG_CLEARING.md committed before the target measurement"),
"U07": ("met", "Report 'Inputs' and DATA_LOCATION.md"),
"U08": ("met", "Report lists output files"),
"U09": ("met", "Rule in PREREG section 4 and redo/clearing.py; counted by code"),
"U10": ("met", "redo/test_clearing.py and calibration with known truth"),
"U11": ("met", "Report limits"),
"U21": ("met", "Only public material (imagery, OSM, press titles) reached the model; the login was typed by the user into a terminal, not into the chat"),
"U22": ("not applicable", "No private person identified"),
"U23": ("not applicable", "No witness material"),
"U26": ("not applicable", "No text-retrieval tool built in this session"),
"U29": ("met", "User filled the 69-cell label sheet; compared in redo/results/clearing/labels/user_check.json"),
"U30": ("not met", "Press items (secondary) were not checked against primary documents"),
"U31": ("met", "Generic user agent 'research-script/1.0'; every request in logs/outbound_requests.log; two web searches added by hand"),
"U34": ("met", "Commits after each step in the git log"),
"U36": ("met", "Fresh subagent checked the report wording; see DECISIONS wording log"),
}
rows = list(csv.DictReader(open("redo/compliance_template.csv", encoding="utf-8")))
assert {r["rule_id"] for r in rows} == set(S), set(S) ^ {r["rule_id"] for r in rows}
for r in rows:
    r["status"], r["reason_or_evidence"] = S[r["rule_id"]]
with open("redo/compliance_clearing.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n"); w.writeheader(); w.writerows(rows)
from collections import Counter
print(Counter(r["status"] for r in rows))

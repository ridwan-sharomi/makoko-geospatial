"""Fills redo/compliance_template.csv into redo/compliance_reclamation.csv (session 2). Run: python -I redo/compliance_reclamation_build.py"""
import csv
import sys
sys.stdout.reconfigure(encoding="utf-8")
R = "redo/results/reclamation/"
S = {
"R01": ("not met", "No photo or video viewed, dated or geolocated; list of what appears to exist in redo/GROUND_EVIDENCE_R01_RECLAMATION.md"),
"R02": ("met", "Report 'Inputs and outputs' and 'Read first': Sentinel-2, Sentinel-1 (descriptive), session 1 map; no ground evidence used"),
"R03": ("not applicable", "No lists of affected people used"),
"R04": ("met", f"{R}months.csv and reclamation_report.html: dates used for every month's state and for the baseline; maps name both dates"),
"R05": ("met", f"{R}maps/month_*.png: date written under each panel"),
"R06": ("met", "Report: state is 'as of the dates listed', ages in days, months with no usable date, no usable date 2026-06-23 to 2026-10-01"),
"R07": ("met", "Report names the analyst (Claude, AI assistant, for the user) and the supplier (Copernicus Sentinel-1/2)"),
"R08": ("not met", "Not done jointly with SERAC or any local organisation"),
"R09": ("not met", "Reader's technical literacy not assessed; accuracy given in plain terms with limits"),
"R10": ("met", "Two labellers: me and the user (60 cells); agreement in redo/results/reclamation/labels/user_check.json (80%, kappa 0.55); labellers are not several independent experts"),
"R11": ("not met", "No scoring of labellers against peers or experts"),
"R12": ("met", "Stated: all labels are mine, no volunteers, no expert labels (label_stats.json, report)"),
"R13": ("not met", "No second relabelling of a random subset by me"),
"R14": ("not applicable", "Threshold favours precision (D8), not recall"),
"R15": ("met", "Label U (unclear) exists and was used for 13 of 30 session 1 flagged cells"),
"R16": ("not met", "Pre-registered and answer-key tested (with three disclosed amendments), but the label task was not user-tested before use"),
"R17": ("met", f"{R}selection.json, grid_summary.csv, calibration_rows.csv: threshold on V1 and V2, reported on H1 and H2 (H1 empty, stated)"),
"R18": ("met", "Pre-registration section 5 and DECISIONS D8: precision favoured, why"),
"R19": ("met", "Report accuracy section: recall by block size and type, false detections in water and land, 3-cell blocks missed by design"),
"R20": ("met", "Stated rule: cells not SCL-clear on a date are missing on that date; dates under 50% clear in AOI-R are unusable (not an entropy rule)"),
"R21": ("met", "Accuracy tested before use (answer key, synthetic blocks, null water and land, held-out family, controls on the real period, optical sample)"),
"R22": ("met", "Report 'Limits' and CHECKS 'Not checked'"),
"R23": ("met", "Hedged wording; 15 reviewer findings applied (DECISIONS wording log)"),
"R24": ("met", "Areas about, to the nearest 0.5 ha; exact cell counts only in CSV files"),
"R25": ("not met", "Only a short misuse note in the report, no formal risk assessment"),
"R26": ("not applicable", "Nothing shared or published; kept in the repository"),
"R27": ("met", "Report limits: a map of this kind could be misused against the people affected"),
"R28": ("not applicable", "No names collected or used"),
"R29": ("not met", "No authority's account sought"),
"R30": ("not applicable", "No authority material examined"),
"R31": ("not met", "No interviews; stated in GROUND_EVIDENCE_R01_RECLAMATION.md"),
"R32": ("not applicable", "No letters cited"),
"R33": ("met", "All results, including the empty footprint, the first-run result before amendment A2, the empty family H1 and weak checks, are in the report and result files"),
"U01": ("met", "redo/PREREG_RECLAMATION.md committed (ca3dc8a) before any measurement; amendments A1 to A3 are dated and say what was seen"),
"U07": ("met", "Report 'Inputs and outputs' and redo/DATA_LOCATION.md"),
"U08": ("met", "Report lists output files"),
"U09": ("met", "Rule in PREREG section 4 (amended) and redo/reclaim2.py; counted by code"),
"U10": ("met", "redo/test_reclamation.py (fails on six wrong versions) and calibration with known truth"),
"U11": ("met", "Report limits"),
"U21": ("met", "Only public material reached the model; two web searches with public words only"),
"U22": ("not applicable", "No private person identified"),
"U23": ("not applicable", "No witness material"),
"U26": ("not applicable", "No text-retrieval tool built in this session"),
"U29": ("met", "User filled the 60-cell label sheet; compared in redo/results/reclamation/labels/user_check.json"),
"U30": ("not met", "Press items (secondary) were not checked against primary documents"),
"U31": ("met", "No new download; two web searches added by hand to logs/outbound_requests.log"),
"U34": ("met", "Commits after each step in the git log"),
"U36": ("met", "Fresh subagent checked the report wording; DECISIONS_REDO2.md wording log"),
}
rows = list(csv.DictReader(open("redo/compliance_template.csv", encoding="utf-8")))
assert {r["rule_id"] for r in rows} == set(S), set(S) ^ {r["rule_id"] for r in rows}
for r in rows:
    r["status"], r["reason_or_evidence"] = S[r["rule_id"]]
with open("redo/compliance_reclamation.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
from collections import Counter
print(Counter(r["status"] for r in rows))

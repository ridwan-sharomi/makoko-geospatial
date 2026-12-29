"""Rebuilds every reclamation result from the saved data: test, calibration, measurement, maps, label sample, label stats, report.
Never downloads. Run from the worktree root: python -I redo/run_all_reclaim.py"""
import subprocess, sys
PY = sys.executable
STEPS = ["redo/test_reclamation.py", "redo/calibrate_reclaim.py", "redo/measure_reclaim.py", "redo/figures_reclaim.py",
         "redo/labels_reclaim.py", "redo/label_stats_reclaim.py", "redo/report_reclaim.py"]
for s in STEPS:
    r = subprocess.run([PY, "-W", "ignore", "-I", s], capture_output=True, text=True, encoding="utf-8")
    print(("ok   " if r.returncode == 0 else "FAIL ") + s)
    if r.returncode:
        print(r.stdout[-1500:], r.stderr[-1500:])
        sys.exit(1)

"""Rebuilds every clearing result from the saved data: test, calibration, measurement, maps, label sample, label stats, report.
Never downloads. Run from the worktree root: python -I redo/run_all.py"""
import subprocess, sys
PY = sys.executable
STEPS = ["redo/test_clearing.py", "redo/calibrate.py", "redo/measure.py", "redo/figures.py", "redo/labels.py", "redo/label_stats.py", "redo/report.py"]
for s in STEPS:
    r = subprocess.run([PY, "-W", "ignore", "-I", s], capture_output=True, text=True, encoding="utf-8")
    print(("ok   " if r.returncode == 0 else "FAIL ") + s)
    if r.returncode:
        print(r.stdout[-1500:], r.stderr[-1500:])
        sys.exit(1)

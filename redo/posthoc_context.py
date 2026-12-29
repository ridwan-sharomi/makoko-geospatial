"""Context figures for the post hoc notes: the earlier round's area, the first Sentinel-1D pass, and the commit times.

Reads only: results/radar_main.json (earlier round), the scene list, and git's own log. Needs the full repository, so it
is not run in the public package, which carries its output. Commit times are set by the author's computer: not a trusted
timestamp.
Run: .venv/Scripts/python -I redo/posthoc_context.py
"""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rdio  # noqa: E402

COMMITS = {"rule_and_expected_result": "a2f3958", "detector_and_calibration": "0d89e5b",
           "target_download": "94240a9", "frozen_result": "56201f6"}


def main():
    old = json.load(open("results/radar_main.json", encoding="utf-8"))
    runs = sorted(old["run_areas_ha"].values())
    when = {k: subprocess.run(["git", "show", "-s", "--format=%aI", c], capture_output=True, text=True,
                              check=True).stdout.strip() for k, c in COMMITS.items()}
    t = {k: datetime.fromisoformat(v) for k, v in when.items()}
    s1d = [s["date"] for s in rdio.s1_scenes() if s["platform"].upper().endswith("1D")]
    res = {
        "earlier_round": {"source": "results/radar_main.json", "area_ha": old["cleared_ha"], "runs": len(runs),
                          "min_ha": runs[0], "max_ha": runs[-1]},
        "first_s1d_date": min(s1d),
        "commits": when,
        "minutes_rule_to_result": round((t["frozen_result"] - t["rule_and_expected_result"]).total_seconds() / 60),
        "minutes_download_to_result": round((t["frozen_result"] - t["target_download"]).total_seconds() / 60),
    }
    out = Path("redo/results/clearing_posthoc/context.json")
    out.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()

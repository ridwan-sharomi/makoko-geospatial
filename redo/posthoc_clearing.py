"""Post hoc checks on the frozen clearing result. Decided after the result was known; nothing here was specified in advance.

Uses the frozen baseline, threshold and rule through the project's own functions. Stops unless it first reproduces the
frozen counts (box, outside, control boxes). Writes only to redo/results/clearing_posthoc/ (or the folder given with --out).

  placebo.csv      the frozen rule run on four earlier years: cells flagged in the box, outside it and in the control boxes
  settings.csv     area at the 15 grid settings, and with the built-up threshold moved by 0.5, 1 and 2 dB
  distance.csv     share of built-up cells flagged, by distance from the mapped power line
  posthoc.json     persistence, drop sizes, label statistics with intervals, and the figures the paper prints

Run: .venv/Scripts/python -I redo/posthoc_clearing.py [--out DIR]
"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
import numpy as np  # noqa: E402
import shapely  # noqa: E402
from scipy import stats  # noqa: E402
from redo import accuracy as A, clearing as C, measure as M, rdio  # noqa: E402
from redo.label_stats import wilson  # noqa: E402

FROZEN = Path("redo/results/clearing")
BANDS = (0, 15, 30, 50, 100, 150, 200, 300, 500, 2000)
SHIFTS = (-2, -1, -0.5, 0, 0.5, 1, 2)
DRAWS, SEED = 200_000, 20261229
HA = 0.01  # 10 m cells


def write(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def distances(mask, lines):
    _, _, x, y = M.cell_centres(mask)
    p = shapely.points(x, y)
    return np.min([shapely.distance(line, p) for line in lines], axis=0)


def labels(n_flagged, n_unflagged):
    """Each labeller's counts, with the area their labels imply if weighted to the whole box."""
    d = FROZEN / "labels"
    key = {r["id"]: r["flagged_by_radar"] == "1" for r in csv.DictReader(open(d / "label_key.csv", encoding="utf-8"))}
    who = {"ai": {r["id"]: r["label"] for r in csv.DictReader(open("redo/labels_claude.csv", encoding="utf-8"))},
           "author": {r["id"]: r["label_user"].strip().upper()
                      for r in csv.DictReader(open(d / "label_sheet.csv", encoding="utf-8"))}}
    out = {}
    for name, lab in who.items():
        c = {f: {k: sum(1 for i in key if key[i] == f and lab[i] == k) for k in "GSU"} for f in (True, False)}
        g1, s1, g0, s0 = c[True]["G"], c[True]["S"], c[False]["G"], c[False]["S"]
        rng = np.random.default_rng(SEED)
        p1 = rng.beta(g1 + .5, s1 + .5, DRAWS)
        p0 = rng.beta(g0 + .5, s0 + .5, DRAWS)
        found, missed = n_flagged * p1, n_unflagged * p0
        area, recall = (found + missed) * HA, found / (found + missed)
        pf, pu = g1 / (g1 + s1), g0 / (g0 + s0)
        out[name] = {
            "flagged_G_of_GS": [g1, g1 + s1], "flagged_unclear": c[True]["U"], "flagged_wilson95": wilson(g1, g1 + s1),
            "unflagged_G_of_GS": [g0, g0 + s0], "unflagged_unclear": c[False]["U"],
            "unflagged_wilson95": wilson(g0, g0 + s0),
            "fisher_two_sided_p": float(f"{stats.fisher_exact([[g1, s1], [g0, s0]])[1]:.2g}"),
            "implied_area_ha": round((n_flagged * pf + n_unflagged * pu) * HA, 1),
            "implied_area_ha_95": [round(float(v), 1) for v in np.percentile(area, [2.5, 97.5])],
            "implied_recall": round(n_flagged * pf / (n_flagged * pf + n_unflagged * pu), 2),
            "implied_recall_95": [round(float(v), 2) for v in np.percentile(recall, [2.5, 97.5])]}
    return out


def main():
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else Path("redo/results/clearing_posthoc")
    summ = json.load(open(FROZEN / "summary.json", encoding="utf-8"))
    periods = list(csv.DictReader(open(FROZEN / "pairs_periods.csv", encoding="utf-8")))
    drop, minc = summ["parameters"]["drop_db"], summ["parameters"]["min_cells"]
    scenes = rdio.s1_scenes()
    aoi, ctrl = A.box_mask(A.AOI), A.control_mask()
    rest = ~aoi & ~ctrl

    # ---- the frozen result first
    R = M.compute(scenes, drop, minc)
    b, after, tb, built, flags = R["b_db"], R["a_dbs"][-1], R["t_built"], R["built"], R["flags"]
    f = flags[-1]
    box, outside, inctrl = (int((f & m).sum()) for m in (aoi, rest, ctrl))
    want = (summ["final"]["cells_aoi"], summ["final"]["cells_window"] - summ["final"]["cells_aoi"]
            - int(periods[-1]["flagged_control"]), int(periods[-1]["flagged_control"]))
    if (box, outside, inctrl) != want:
        sys.exit(f"STOPPED: got {(box, outside, inctrl)}, frozen result has {want}. Nothing written.")
    n_built = int((built & aoi).sum())
    out.mkdir(parents=True, exist_ok=True)

    # ---- settings and threshold
    rows = [{"varied": "grid", "drop_db": d, "min_cells": m, "threshold_shift_db": 0,
             "cells_box": int((C.cleared(b, after, tb, d, m) & aoi).sum())} for d in A.GRID_DROP for m in A.GRID_MIN]
    rows += [{"varied": "threshold", "drop_db": drop, "min_cells": minc, "threshold_shift_db": s,
              "cells_box": int((C.cleared(b, after, tb + s, drop, minc) & aoi).sum())} for s in SHIFTS]
    for r in rows:
        r["ha_box"] = round(r["cells_box"] * HA, 2)
    write(out / "settings.csv", rows)
    grid = [r["ha_box"] for r in rows if r["varied"] == "grid"]
    shift = {r["threshold_shift_db"]: r["ha_box"] for r in rows if r["varied"] == "threshold"}

    # ---- distance: every built-up cell is the comparator
    lines = M.power_lines()
    d_built, d_flag = distances(built & aoi, lines), distances(f & aoi, lines)
    rows = []
    for lo, hi in zip(BANDS, BANDS[1:]):
        n = int(((d_built >= lo) & (d_built < hi)).sum())
        k = int(((d_flag >= lo) & (d_flag < hi)).sum())
        rows.append({"from_m": lo, "to_m": hi, "built_cells": n, "flagged_cells": k,
                     "share_flagged": round(k / n, 4) if n else ""})
    assert sum(r["built_cells"] for r in rows) == n_built and sum(r["flagged_cells"] for r in rows) == box
    write(out / "distance.csv", rows)

    # ---- the same rule on four earlier years
    cache, rows = {}, []

    def comp(ss):
        for s in ss:
            if s["path"] not in cache:
                cache[s["path"]] = rdio.read_s1(s["path"])
        return C.to_db(C.composite_linear([cache[s["path"]][0] for s in ss], [cache[s["path"]][2] for s in ss]))

    for year in (2021, 2022, 2023, 2024):
        for y, (base, groups) in A.families(scenes, [year]).items():
            bb = comp(base)
            tt = C.t_built(bb)
            bu = np.isfinite(bb) & (bb >= tt)
            for g in groups:
                ff = C.cleared(bb, comp(g), tt, drop, minc)
                nb, nc = int((bu & aoi).sum()), int((bu & ctrl).sum())
                kb, kc = int((ff & aoi).sum()), int((ff & ctrl).sum())
                rows.append({"baseline_year": y, "after_first": g[0]["date"], "after_last": g[-1]["date"],
                             "built_box": nb, "flagged_box": kb, "share_box": round(kb / nb, 4),
                             "flagged_outside": int((ff & rest).sum()), "built_control": nc, "flagged_control": kc,
                             "share_control": round(kc / nc, 4)})
        cache.clear()
    write(out / "placebo.csv", rows)
    fb, fo = [r["flagged_box"] for r in rows], [r["flagged_outside"] for r in rows]
    held = [r for r in rows if r["baseline_year"] in (2023, 2024)]
    top = max(rows, key=lambda r: r["flagged_box"])

    # ---- persistence, drop size, labels
    stack = np.sum([x & aoi for x in flags], axis=0)[f & aoi]
    ever = np.any([x & aoi for x in flags], axis=0)
    fall = (b - after)[f & aoi]
    res = {
        "note": "Post hoc: decided and run after the frozen result was known.",
        "reproduced_frozen_counts": {"box": box, "outside_box_and_controls": outside, "control_boxes": inctrl},
        "built_cells_box": n_built, "share_flagged_box": round(box / n_built, 4),
        "outside_controls_ha": round((box + outside) * HA, 2),
        "placebo": {"composites": len(rows), "median_box": float(np.median(fb)), "max_box": max(fb),
                    "max_share_box": max(r["share_box"] for r in rows),
                    "max_box_dates": [top["after_first"], top["after_last"]],
                    "max_outside": max(fo), "last_after_date": max(r["after_last"] for r in rows),
                    "ratio_result_to_max": round(box / max(fb), 1)},
        "control_worst_held_out": {"max_share": max(r["share_control"] for r in held),
                                   "composites_over_1pct": sum(r["share_control"] > .01 for r in held),
                                   "composites": len(held)},
        "settings_ha": {"grid_n": len(grid), "grid_min": min(grid), "grid_max": max(grid),
                        "shift": {f"{k:+g}": v for k, v in shift.items()}},
        "distance": {"built_median_m": round(float(np.median(d_built)), 1), "flagged_median_m": round(float(np.median(d_flag)), 1),
                     **{f"built_share_gt{t}": round(float((d_built > t).mean()), 4) for t in (30, 100)},
                     **{f"flagged_share_gt{t}": round(float((d_flag > t).mean()), 4) for t in (30, 100)}},
        "persistence": {"periods": len(flags), "final_cells": box, "flagged_in_5_or_more": int((stack >= 5).sum()),
                        "flagged_some_time_not_at_end": int((ever & ~f).sum())},
        "drop_db": {"p25": round(float(np.percentile(fall, 25)), 1), "median": round(float(np.median(fall)), 1),
                    "share_under_4db": round(float((fall < 4).mean()), 3)},
        "labels": labels(box, n_built - box),
        "block_interior_free_of_mixing": {str(k): round((k - 2) ** 2 / k ** 2, 2) for k in (3, 5, 8)},
    }
    (out / "posthoc.json").write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(res, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()

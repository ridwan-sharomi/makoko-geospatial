"""Answer-key calibration for the reclamation footprint (R17 to R19, R21). Pre-registered in redo/PREREG_RECLAMATION.md section 5.
Reads the saved S2 data (never downloads). Writes redo/results/reclamation/usable_dates.csv, calibration_rows.csv,
grid_summary.csv and selection.json. Deterministic (fixed seeds, sorted output, no timestamps).
Run: python -I redo/calibrate_reclaim.py"""
import csv
import json
import os
import sys
import numpy as np
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from redo import reclaim2 as R

OUT = "redo/results/reclamation"
SEED = 20260
SIZES = (3, 5, 8)
PER_SIZE = 12
MARGIN = 4
LAND_CROP = (0, 110, 100, 480)         # cols, rows kept for the stable-land null (added after the first target run, see DECISIONS)
CROP = (330, 427, 10, 480)              # cols, rows kept for the answer key (control water plus a margin)
FP_MAX = 0.005                          # false-detection ceiling on validation null runs (pre-registered)
ONSET_INDEX = 3                         # blocks change from the start of the 4th after month
MODES = ("null", "full", "partial", "mixed")


def place_blocks(seed=SEED):
    """[(size, r, c)] in full-window coordinates: non-overlapping squares inside control water, MARGIN cells apart."""
    rng = np.random.default_rng(seed)
    c0, c1, r0, r1 = R.CTRL_WATER
    taken = np.zeros((R.H, R.W), bool)
    out = []
    for size in sorted(SIZES, reverse=True):
        n, tries = 0, 0
        while n < PER_SIZE and tries < 50000:
            tries += 1
            r = int(rng.integers(r0, r1 - size)); c = int(rng.integers(c0, c1 - size))
            if taken[max(0, r - MARGIN):r + size + MARGIN, max(0, c - MARGIN):c + size + MARGIN].any():
                continue
            taken[r:r + size, c:c + size] = True
            out.append((size, r, c))
            n += 1
    return sorted(out)


def block_mask(blocks, size=None):
    m = np.zeros((R.H, R.W), bool)
    for s, r, c in blocks:
        if size is None or s == size:
            m[r:r + s, c:c + s] = True
    return m


def land_pool(o):
    g, s = [], []
    for box in R.CTRL_LAND:
        c0, c1, r0, r1 = box
        ok = o["clear"][r0:r1, c0:c1] & np.isfinite(o["g"][r0:r1, c0:c1]) & np.isfinite(o["s"][r0:r1, c0:c1])
        g.append(o["g"][r0:r1, c0:c1][ok]); s.append(o["s"][r0:r1, c0:c1][ok])
    return np.concatenate(g), np.concatenate(s)


def injected_mndwi(o, mask, weight, ref):
    """MNDWI of one date where the cells in `mask` are replaced by (1 - weight) x own value + weight x a random clear control-land
    cell of the same scene (weight 1 = full land, 0.5 = half). Seeded by the item id."""
    g, s = o["g"].copy(), o["s"].copy()
    idx = np.nonzero(mask & o["clear"])
    pg, ps = land_pool(o)
    rng = np.random.default_rng(int("".join(ch for ch in o["item"] if ch.isdigit())[:12]) % (2 ** 31) + SEED)
    d = rng.integers(0, len(pg), size=len(idx[0]))
    g[idx] = (1 - weight) * g[idx] + weight * pg[d]
    s[idx] = (1 - weight) * s[idx] + weight * ps[d]
    return np.where(o["clear"], R.mndwi_refl(g, s) - ref, np.nan)


def family_arrays(fam, mode, obs_by_key, refs, blocks, crop=None):
    """{(date, item): MNDWI array cropped} for the usable dates of a family under one answer-key mode."""
    b0, b1, m0, m1, _ = R.FAMILIES[fam]
    last = R.month_ends(m0, m1)[-1]
    onset = R.month_ends(m0, m1)[ONSET_INDEX] + "-01"
    mask = block_mask(blocks)
    c0, c1, r0, r1 = crop or CROP
    out = {}
    for k, o in sorted(obs_by_key.items()):
        if not (b0 <= k[0] and k[0][:7] <= last):
            continue
        ref = refs[o["item"]]                          # reference level of the original scene (before any injection)
        if mode == "null":
            m = R.rel_index(o, ref)
        elif mode == "mixed":
            m = injected_mndwi(o, mask, 1.0 if k[0] >= onset else 0.5, ref)
        elif k[0] < onset:
            m = R.rel_index(o, ref)
        else:
            m = injected_mndwi(o, mask, 1.0 if mode == "full" else 0.5, ref)
        out[k] = m[r0:r1, c0:c1].astype("float32")
    return out


def evaluate_land(fs, params, origin="any"):
    """False-detection rates of the footprint over stable control land (boxes A and B) in a null run: per month, flagged / valid baseline cells."""
    base, stats, used = fs
    if base is None:
        return None
    c0, c1, r0, r1 = LAND_CROP
    lm = np.zeros(base.shape, bool)
    for a0, a1, b0, b1 in R.CTRL_LAND:
        lm[b0 - r0:b1 - r0, a0 - c0:a1 - c0] = True
    nvalid = int((lm & np.isfinite(base)).sum())
    return [float((R.footprint_from(base, stats[mo], *params, origin=origin) & lm).sum() / max(nvalid, 1)) for mo in stats]


def evaluate(fam, mode, fs, blocks, params):
    """Metrics for one family, mode and grid point."""
    c0, c1, r0, r1 = CROP
    base, stats, used = fs
    if base is None:
        return None
    fp = {mo: R.footprint_from(base, stats[mo], *params) for mo in stats}
    months = R.month_ends(R.FAMILIES[fam][2], R.FAMILIES[fam][3])
    wc0, wc1, wr0, wr1 = R.CTRL_WATER
    cw = np.zeros(base.shape, bool)
    cw[wr0 - r0:wr1 - r0, wc0 - c0:wc1 - c0] = True
    nvalid = int((cw & np.isfinite(base)).sum())
    res = {"months": months, "null_rates": [], "recall": {}, "found": {}, "delay": {}}
    for mo in months:
        res["null_rates"].append(float((fp[mo] & cw).sum() / max(nvalid, 1)))
    if mode != "null":
        for size in SIZES:
            bl = [b for b in blocks if b[0] == size]
            tot = hit = found = 0
            delays = []
            for _, r, c in bl:
                rr, cc = r - r0, c - c0
                n_in = [int(fp[mo][rr:rr + size, cc:cc + size].sum()) for mo in months]
                tot += size * size
                hit += n_in[-1]
                if n_in[-1] * 2 >= size * size:
                    found += 1
                    first = next(i for i in range(len(months)) if all(n * 2 >= size * size for n in n_in[i:]))
                    delays.append(max(first - ONSET_INDEX, 0))
            res["recall"][size] = hit / tot
            res["found"][size] = found / len(bl)
            res["delay"][size] = float(np.median(delays)) if delays else None
    return res


def main():
    os.makedirs(OUT, exist_ok=True)
    obs, skipped = R.load_obs("2023-12-01", "2026-12-31")
    status, q = R.usable_dates(obs)
    with open(f"{OUT}/usable_dates.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["date", "item", "status", "clear_share_aoi_r", "control_water_median_mndwi", "land_pool_cells"])
        for o in sorted(obs, key=lambda x: (x["date"], x["item"])):
            sh, wm, _ = q[o["item"]]
            w.writerow([o["date"], o["item"], status[o["item"]], f"{sh:.3f}", f"{wm:.4f}", R.land_pool_size(o)])
        for s in sorted(skipped, key=lambda x: (x["date"], x["item"])):
            w.writerow([s["date"], s["item"], "no green and SWIR saved (below 1% clear, or a second item on the same date)", "", "", ""])
    print("usable", sum(v == "usable" for v in status.values()), "of", len(obs), "| skipped", len(skipped))
    use_all = {(o["date"], o["item"]): o for o in obs if status[o["item"]] == "usable"}
    use = {k: o for k, o in use_all.items() if R.land_pool_size(o) >= R.MIN_LAND_POOL}
    left_out = sorted(k[0] for k in use_all if k not in use)
    print("answer key leaves out (small land pool):", left_out)
    refs = {o["item"]: q[o["item"]][1] for o in obs}
    blocks = place_blocks()
    rows = []
    for fam in ("V1", "V2", "H1", "H2"):
        for mode in MODES:
            arrs = family_arrays(fam, mode, use, refs, blocks)
            n_dates = len(arrs)
            fs = R.family_stats(arrs, fam)
            print(fam, mode, n_dates, "usable dates", flush=True)
            for t in R.GRID_T:
                for d in R.GRID_DROP:
                    for mc in R.GRID_MIN:
                        res = evaluate(fam, mode, fs, blocks, (t, d, mc))
                        if res is None:
                            continue
                        base_row = {"family": fam, "role": R.FAMILIES[fam][4], "mode": mode, "T": t, "drop": d, "min_cells": mc}
                        if mode == "null":
                            rows.append(dict(base_row, size="", metric="null_max_rate", value=f"{max(res['null_rates']):.6f}"))
                            rows.append(dict(base_row, size="", metric="null_mean_rate", value=f"{np.mean(res['null_rates']):.6f}"))
                        else:
                            for size in SIZES:
                                rows.append(dict(base_row, size=size, metric="cell_recall", value=f"{res['recall'][size]:.4f}"))
                                rows.append(dict(base_row, size=size, metric="block_found", value=f"{res['found'][size]:.4f}"))
                                dl = res["delay"][size]
                                rows.append(dict(base_row, size=size, metric="median_delay_months", value="" if dl is None else f"{dl:.1f}"))
    for fam in ("V1", "V2", "H1", "H2"):                 # stable-land null (post hoc addition, reported only; not used in the selection)
        fsl = R.family_stats(family_arrays(fam, "null", use, refs, blocks, LAND_CROP), fam)
        for t in R.GRID_T:
            for d in R.GRID_DROP:
                for mc in R.GRID_MIN:
                    for org, metric in (("any", "null_land_max_rate"), ("water", "null_land_max_rate_water_origin")):
                        rates = evaluate_land(fsl, (t, d, mc), org)
                        if rates is not None:
                            rows.append({"family": fam, "role": R.FAMILIES[fam][4], "mode": "null_land", "T": t, "drop": d, "min_cells": mc,
                                         "size": "", "metric": metric, "value": f"{max(rates):.6f}"})
    rows.sort(key=lambda r: (r["family"], r["mode"], r["T"], r["drop"], r["min_cells"], str(r["size"]), r["metric"]))
    flds = ["family", "role", "mode", "T", "drop", "min_cells", "size", "metric", "value"]
    with open(f"{OUT}/calibration_rows.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=flds, lineterminator="\n")
        w.writeheader(); w.writerows(rows)

    def val(fam, mode, t, d, mc, metric, size=""):
        for r in rows:
            if (r["family"], r["mode"], r["T"], r["drop"], r["min_cells"], r["metric"], str(r["size"])) == (fam, mode, t, d, mc, metric, str(size)):
                return float(r["value"]) if r["value"] != "" else None
        return None
    grid = []
    for t in R.GRID_T:
        for d in R.GRID_DROP:
            for mc in R.GRID_MIN:
                nm = [val(f, "null", t, d, mc, "null_max_rate") for f in ("V1", "V2")]
                rc = [val(f, "full", t, d, mc, "cell_recall", 5) for f in ("V1", "V2")]
                nh = [val(f, "null", t, d, mc, "null_max_rate") for f in ("H1", "H2")]
                lv = [val(f, "null_land", t, d, mc, "null_land_max_rate") for f in ("V1", "V2")]
                lh = [val(f, "null_land", t, d, mc, "null_land_max_rate") for f in ("H1", "H2")]
                lvw = [val(f, "null_land", t, d, mc, "null_land_max_rate_water_origin") for f in ("V1", "V2")]
                lhw = [val(f, "null_land", t, d, mc, "null_land_max_rate_water_origin") for f in ("H1", "H2")]
                grid.append({"T": t, "drop": d, "min_cells": mc,
                             "val_null_max_rate": max(x for x in nm if x is not None), "val_recall_5_full": float(np.mean([x for x in rc if x is not None])),
                             "held_null_max_rate": max(x for x in nh if x is not None),
                             "val_land_null_max_rate": max(x for x in lv if x is not None), "held_land_null_max_rate": max(x for x in lh if x is not None),
                             "val_land_null_max_rate_water_origin": max(x for x in lvw if x is not None),
                             "held_land_null_max_rate_water_origin": max(x for x in lhw if x is not None)})
    ok = [g for g in grid if g["val_null_max_rate"] <= FP_MAX]
    if ok:
        best = sorted(ok, key=lambda g: (-g["val_recall_5_full"], -g["drop"], -g["min_cells"], g["T"]))[0]
        why = "highest validation recall of 5-cell full blocks among grid points with a false-detection maximum of at most 0.5%"
    else:
        best = sorted(grid, key=lambda g: (g["val_null_max_rate"], -g["val_recall_5_full"], -g["drop"], -g["min_cells"], g["T"]))[0]
        why = "no grid point met 0.5%: the smallest false-detection maximum won"
    with open(f"{OUT}/grid_summary.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(grid[0].keys()), lineterminator="\n")
        w.writeheader()
        for g in grid:
            w.writerow({k: (f"{v:.6f}" if isinstance(v, float) else v) for k, v in g.items()})
    sel = {"T": best["T"], "drop": best["drop"], "min_cells": best["min_cells"], "rule": why, "n_grid_points_meeting_ceiling": len(ok),
           "answer_key_dates_left_out_small_land_pool": left_out, "blocks": len(blocks)}
    with open(f"{OUT}/selection.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(sel, f, indent=1, sort_keys=True)
    print("selected", sel)


if __name__ == "__main__":
    main()

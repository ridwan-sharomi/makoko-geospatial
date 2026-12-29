"""Threshold choice on validation pairs and accuracy on held-out pairs (pre-registered rule: PREREG_CLEARING.md section 5).
Writes redo/results/clearing/calibration_rows.csv (one row per family, after group, kind, DROP, MIN_CELLS), grid_summary.csv,
selection.json. Run: python -I redo/calibrate.py"""
import csv, json, os, sys
import numpy as np
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from redo import rdio, clearing as C, accuracy as A

OUT = "redo/results/clearing"
VALID, HELD = (2021, 2022), (2023, 2024)
SEED = 20261122


def run(scenes_all=None, verbose=True):
    scenes = scenes_all or rdio.s1_scenes()
    cache = {}
    def get(s):
        if s["path"] not in cache:
            cache[s["path"]] = rdio.read_s1(s["path"])
        return cache[s["path"]]
    fams = A.families(scenes, VALID + HELD)
    rows = []
    for y, (base, groups) in sorted(fams.items()):
        bl = [get(s) for s in base]
        b_lin = C.composite_linear([x[0] for x in bl], [x[2] for x in bl])
        b_db = C.to_db(b_lin)
        tb = C.t_built(b_db)
        built = np.isfinite(b_db) & (b_db >= tb)
        blocks = A.place_blocks(built, SEED + y)
        inj_any = A.block_mask(blocks)
        built_ctrl = built & A.control_mask()
        zero = np.zeros_like(inj_any)
        pool_mask = np.isfinite(b_db) & (b_db < tb - 3)
        pool_mask[:, :300] = False
        for gi, g in enumerate(groups):
            sc = [get(s) for s in g]
            masks = [x[2] for x in sc]
            variants = {"null": [x[0] for x in sc]}
            for kind in ("full", "partial"):
                rng = np.random.default_rng(SEED + 7 * y + gi + (0 if kind == "full" else 100))
                variants[kind] = [A.inject(x[0], blocks, x[0][pool_mask], kind, rng) for x in sc]
            dbs = {k: C.to_db(C.composite_linear(v, masks)) for k, v in variants.items()}
            for kind, adb in dbs.items():
                for d in A.GRID_DROP:
                    for m in A.GRID_MIN:
                        flag = C.cleared(b_db, adb, tb, d, m)
                        r = A.score(flag, blocks, built_ctrl, zero if kind == "null" else inj_any)
                        rows.append(dict(year=y, group=gi, first=g[0]["date"], last=g[-1]["date"], kind=kind, drop=d, min_cells=m,
                                         t_built=round(tb, 3), **r))
        if verbose:
            print("family", y, "baseline", base[0]["date"], base[-1]["date"], "groups", len(groups), "T_BUILT", round(tb, 2),
                  "blocks", len(blocks))
    return rows


def aggregate(rows, years, kind, d, m):
    sel = [r for r in rows if r["year"] in years and r["kind"] == kind and r["drop"] == d and r["min_cells"] == m]
    t = {k: sum(r[k] for r in sel) for k in sel[0] if k.startswith(("fp", "built", "inj", "hit", "blocks", "found"))}
    return t


def choose(rows):
    """The pre-registered rule."""
    cand = []
    for d in A.GRID_DROP:
        for m in A.GRID_MIN:
            n = aggregate(rows, VALID, "null", d, m)
            f = aggregate(rows, VALID, "full", d, m)
            fp_rate = n["fp"] / max(n["built_cells"], 1)
            rec = f["hit_5"] / max(f["inj_5"], 1)
            cand.append((d, m, fp_rate, rec))
    ok = [c for c in cand if c[2] <= 0.01]
    if ok:
        best = sorted(ok, key=lambda c: (-round(c[3], 6), -c[0], -c[1]))[0]
        why = "highest validation recall of 5-cell full blocks among grid points with validation false-detection rate <= 1%"
    else:
        best = sorted(cand, key=lambda c: (c[2], -c[0], -c[1]))[0]
        why = "no grid point reached 1%: smallest validation false-detection rate"
    return best, why, cand


def main():
    rows = run()
    os.makedirs(OUT, exist_ok=True)
    keys = list(rows[0].keys())
    rows.sort(key=lambda r: (r["year"], r["group"], r["kind"], r["drop"], r["min_cells"]))
    with open(f"{OUT}/calibration_rows.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, lineterminator="\n"); w.writeheader(); w.writerows(rows)
    best, why, cand = choose(rows)
    summ = []
    for d in A.GRID_DROP:
        for m in A.GRID_MIN:
            rec = {"drop": d, "min_cells": m}
            for tag, yrs in (("val", VALID), ("held", HELD)):
                n = aggregate(rows, yrs, "null", d, m)
                rec[f"{tag}_fp_rate"] = round(n["fp"] / max(n["built_cells"], 1), 5)
                rec[f"{tag}_fp_cells"] = n["fp"]
                for kind in ("full", "partial"):
                    a = aggregate(rows, yrs, kind, d, m)
                    for s in A.SIZES:
                        rec[f"{tag}_{kind}_recall_{s}"] = round(a[f"hit_{s}"] / max(a[f"inj_{s}"], 1), 4)
                        rec[f"{tag}_{kind}_blocks_{s}"] = round(a[f"found_{s}"] / max(a[f"blocks_{s}"], 1), 4)
            summ.append(rec)
    with open(f"{OUT}/grid_summary.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summ[0].keys()), lineterminator="\n"); w.writeheader(); w.writerows(summ)
    sel = {"drop_db": best[0], "min_cells": best[1], "validation_fp_rate": round(best[2], 5), "validation_recall_5_full": round(best[3], 4), "rule": why}
    json.dump(sel, open(f"{OUT}/selection.json", "w", encoding="utf-8"), indent=1, sort_keys=True)
    print(json.dumps(sel, indent=1))
    h = [r for r in summ if (r["drop"], r["min_cells"]) == (best[0], best[1])][0]
    print("chosen point, validation vs held-out:")
    for k in sorted(h):
        print(" ", k, h[k])


if __name__ == "__main__":
    main()

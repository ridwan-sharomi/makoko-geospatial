"""Measures the reclamation footprint of the target family T (baseline 2025-09 to 2025-11, monthly steps 2025-12 to 2026-11) with the
threshold chosen by redo/calibrate_reclaim.py, and its overlap with session 1's flagged cells. Pre-registered in
redo/PREREG_RECLAMATION.md (with amendment A1). Writes redo/results/reclamation/. No network, no clock. Run: python -I redo/measure_reclaim.py"""
import calendar
import csv
import datetime as dt
import json
import os
import sys
import numpy as np
from scipy import ndimage
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from redo import rdio, reclaim2 as R, clearing as C

OUT = "redo/results/reclamation"
S1DIR = "redo/results/clearing"
FAM = "T"
CHAIN = (541520, 720280)
SHIFT_SEED, N_SHIFTS, MAX_SHIFT = 4242, 200, 60
S2_END = "2026-11-20"                   # last saved S2 date: November 2026 is a part month
S1_BASE = ("2025-09-01", "2025-11-30")
S1_FINAL = ("2026-09-01", "2026-11-02")


def ha_round(cells):
    return round(cells * 0.01 * 2) / 2          # 10 m cells are 0.01 ha; nearest 0.5 ha


def month_end_date(mo):
    y, m = int(mo[:4]), int(mo[5:])
    d = f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"
    return min(d, S2_END)


def load_selection():
    return json.load(open(f"{OUT}/selection.json", encoding="utf-8"))


def compute():
    """Everything the later steps need. Heavy (reads the saved S2 files)."""
    sel = load_selection()
    params = (sel["T"], sel["drop"], sel["min_cells"])
    obs, skipped = R.load_obs("2025-09-01", "2026-12-31")
    status, q = R.usable_dates(obs)
    use = {(o["date"], o["item"]): o for o in obs if status[o["item"]] == "usable"}
    arrs = {k: R.rel_index(o, q[o["item"]][1]) for k, o in use.items()}
    fp, base, used = R.run_family(arrs, FAM, params)
    base_, stats, _ = R.family_stats(arrs, FAM)
    fpm = {mo: R.footprint_from(base_, stats[mo], *params, origin="mixed") for mo in stats}      # reported separately (amendment A2)
    return {"fpm": fpm, "sel": sel, "params": params, "obs": obs, "skipped": skipped, "status": status, "q": q, "use": use, "arrs": arrs,
            "fp": fp, "base": base, "used": used, "months": R.month_ends(R.FAMILIES[FAM][2], R.FAMILIES[FAM][3])}


def flagged_session1():
    """(mask of session 1 final flagged cells in the window grid, {(col, row): first_period_flagged})."""
    m = np.zeros((R.H, R.W), bool)
    first = {}
    for r in csv.DictReader(open(f"{S1DIR}/flagged_final_cells.csv", encoding="utf-8")):
        c, rr = int(r["col"]), int(r["row"])
        m[rr, c] = True
        first[(c, rr)] = int(r["first_period_flagged"])
    return m, first


def shifted(mask, dr, dc):
    out = np.zeros_like(mask)
    h, w = mask.shape
    rs, re_ = max(0, dr), min(h, h + dr)
    cs, ce = max(0, dc), min(w, w + dc)
    out[rs:re_, cs:ce] = mask[rs - dr:re_ - dr, cs - dc:ce - dc]
    return out


def month_table(Rn):
    rows = []
    obs_by_month, skip_by_month = {}, {}
    for o in Rn["obs"]:
        obs_by_month.setdefault(o["date"][:7], []).append(o)
    for s in Rn["skipped"]:
        skip_by_month[s["date"][:7]] = skip_by_month.get(s["date"][:7], 0) + 1
    b0, b1 = R.FAMILIES[FAM][0], R.FAMILIES[FAM][1]
    prev = None
    aoir = R.box_mask(R.AOI_R)
    cw = R.box_mask(R.CTRL_WATER)
    cl = R.box_mask(R.CTRL_LAND[0]) | R.box_mask(R.CTRL_LAND[1])
    for mo in R.month_ends("2025-09", "2026-11"):
        os_ = obs_by_month.get(mo, [])
        st = [Rn["status"][o["item"]] for o in os_]
        row = {"month": mo, "role": "baseline" if mo <= b1[:7] else "after", "items_with_bands": len(os_),
               "usable": sum(s == "usable" for s in st), "cloud_over_half_of_aoi_r": sum(s.startswith("cloud") for s in st),
               "reference_too_small": sum(s.startswith("water reference") for s in st), "items_without_bands_saved": skip_by_month.get(mo, 0),
               "usable_dates": " ".join(sorted(o["date"] for o in os_ if Rn["status"][o["item"]] == "usable"))}
        if mo in Rn["fp"]:
            f = Rn["fp"][mo]
            used = Rn["used"][mo]
            newest = used[-1] if used else ""
            me = month_end_date(mo)
            row.update({"dates_used": " ".join(used), "newest_date_used": newest,
                        "age_days_at_month_end": (dt.date.fromisoformat(me) - dt.date.fromisoformat(newest)).days if newest else "",
                        "new_usable_date_in_month": int(row["usable"] > 0), "month_end_date": me,
                        "cells_window": int(f.sum()), "cells_aoi_r": int((f & aoir).sum()),
                        "ha_aoi_r_approx": ha_round(int((f & aoir).sum())), "ha_window_approx": ha_round(int(f.sum())),
                        "new_vs_previous_aoi_r": int((f & ~prev & aoir).sum()) if prev is not None else int((f & aoir).sum()),
                        "dropped_vs_previous_aoi_r": int((~f & prev & aoir).sum()) if prev is not None else 0,
                        "flagged_control_water": int((f & cw).sum()), "flagged_control_land": int((f & cl).sum()),
                        "mixed_origin_cells_aoi_r_not_a_measure": int((Rn["fpm"][mo] & aoir).sum()),
                        "mixed_origin_cells_window_not_a_measure": int(Rn["fpm"][mo].sum()),
                        "mixed_origin_flagged_control_land": int((Rn["fpm"][mo] & cl).sum())})
            prev = f
        rows.append(row)
    return rows


def main():
    os.makedirs(OUT, exist_ok=True)
    Rn = compute()
    t, drop, minc = Rn["params"]
    fp, base, months = Rn["fp"], Rn["base"], Rn["months"]
    aoir = R.box_mask(R.AOI_R)
    flag, first1 = flagged_session1()
    flag_aoir = flag & aoir
    final = fp[months[-1]]
    mt = month_table(Rn)
    flds = ["month", "role", "items_with_bands", "usable", "cloud_over_half_of_aoi_r", "reference_too_small", "items_without_bands_saved",
            "usable_dates", "dates_used", "newest_date_used", "age_days_at_month_end", "new_usable_date_in_month", "month_end_date",
            "cells_window", "cells_aoi_r", "ha_aoi_r_approx", "ha_window_approx", "new_vs_previous_aoi_r", "dropped_vs_previous_aoi_r", "flagged_control_water", "flagged_control_land",
            "mixed_origin_cells_aoi_r_not_a_measure", "mixed_origin_cells_window_not_a_measure", "mixed_origin_flagged_control_land"]
    with open(f"{OUT}/months.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=flds, lineterminator="\n")
        w.writeheader()
        for r in mt:
            w.writerow({k: r.get(k, "") for k in flds})

    # ---- overlap with session 1 (flagged_final_cells.csv) per month ----
    k1, k3 = np.ones((3, 3), bool), np.ones((7, 7), bool)
    orows = []
    for mo in months:
        f = fp[mo]
        fa = f & aoir
        inter_w, inter_a = f & flag, fa & flag
        near1 = ndimage.binary_dilation(f, k1) & flag
        near3 = ndimage.binary_dilation(f, k3) & flag
        orows.append({"month": mo, "footprint_cells_aoi_r": int(fa.sum()), "flagged_cells_aoi_r": int(flag_aoir.sum()),
                      "intersection_cells_aoi_r": int(inter_a.sum()), "intersection_ha_aoi_r_approx": ha_round(int(inter_a.sum())),
                      "share_of_footprint_in_flagged_aoi_r": f"{inter_a.sum() / max(fa.sum(), 1):.4f}",
                      "share_of_flagged_in_footprint_aoi_r": f"{inter_a.sum() / max(flag_aoir.sum(), 1):.4f}",
                      "intersection_cells_window": int(inter_w.sum()),
                      "flagged_cells_within_1_cell_of_footprint_window": int(near1.sum()),
                      "flagged_cells_within_3_cells_of_footprint_window": int(near3.sum())})
    with open(f"{OUT}/overlap_by_month.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(orows[0].keys()), lineterminator="\n")
        w.writeheader(); w.writerows(orows)

    # ---- context: footprint shifted by random offsets over the same flagged map ----
    rng = np.random.default_rng(SHIFT_SEED)
    fa_final = final & aoir
    obs_inter = int((fa_final & flag).sum())
    sims = []
    for _ in range(N_SHIFTS):
        dr, dc = (int(x) for x in rng.integers(-MAX_SHIFT, MAX_SHIFT + 1, size=2))
        sims.append(int((shifted(fa_final, dr, dc) & flag).sum()))
    sims = np.array(sims)

    # ---- origin class and first month ----
    first_month = {}
    for i, mo in enumerate(months):
        cur = fp[mo]
        for r, c in zip(*np.nonzero(cur)):
            first_month.setdefault((int(c), int(r)), mo)
    per = list(csv.DictReader(open(f"{S1DIR}/pairs_periods.csv", encoding="utf-8")))
    per_by = {int(p["period"]): p for p in per}
    order = {"radar composite ended before the month began": 0, "ranges overlap or the same period": 0, "radar composite began after the month ended": 0}
    for (c, r), mo in first_month.items():
        if not (final[r, c] and flag[r, c] and aoir[r, c]):
            continue
        p = per_by[first1[(c, r)]]
        m0 = mo + "-01"
        m1 = month_end_date(mo)
        if p["after_last"] < m0:
            order["radar composite ended before the month began"] += 1
        elif p["after_first"] > m1:
            order["radar composite began after the month ended"] += 1
        else:
            order["ranges overlap or the same period"] += 1
    origin = {"open_water_before": int((fa_final & np.isfinite(base) & (base >= t)).sum()),
              "mixed_before": int((fa_final & np.isfinite(base) & (base < t)).sum())}
    # cells of the final footprint, one row each
    rows = []
    for r, c in sorted(zip(*np.nonzero(final))):
        r, c = int(r), int(c)
        rows.append({"col": c, "row": r, "easting_m": CHAIN[0] + 10 * c + 5, "northing_m": CHAIN[1] - 10 * r - 5, "in_aoi_r": int(aoir[r, c]),
                     "origin": "open water before" if base[r, c] >= t else "mixed before", "first_month_in_footprint": first_month[(c, r)],
                     "in_session1_flagged_final": int(flag[r, c])})
    with open(f"{OUT}/footprint_final_cells.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader(); w.writerows(rows)

    # ---- polygons by month ----
    from rasterio import features
    from rasterio.transform import Affine
    from pyproj import Transformer
    tr = Transformer.from_crs(32631, 4326, always_xy=True)
    aff = Affine(10, 0, CHAIN[0], 0, -10, CHAIN[1])
    feats = []
    for mo in months:
        for scope, m in (("AOI-R", fp[mo] & aoir), ("window outside AOI-R", fp[mo] & ~aoir)):
            if not m.any():
                continue
            polys = []
            for geom, _ in features.shapes(m.astype("uint8"), mask=m, transform=aff, connectivity=8):
                polys.append([[[round(x, 6), round(y, 6)] for x, y in zip(*tr.transform([p[0] for p in ring], [p[1] for p in ring]))] for ring in geom["coordinates"]])
            feats.append({"type": "Feature", "properties": {"month": mo, "scope": scope, "cells": int(m.sum()), "ha_approx": ha_round(int(m.sum())),
                                                            "dates_used": " ".join(Rn["used"][mo]),
                                                            "note": "cumulative footprint against the baseline; consistent with reclaimed land, not proof"},
                          "geometry": {"type": "MultiPolygon", "coordinates": polys}})
    feats.sort(key=lambda x: (x["properties"]["month"], x["properties"]["scope"]))
    with open(f"{OUT}/footprint_polygons.geojson", "w", encoding="utf-8", newline="\n") as f:
        json.dump({"type": "FeatureCollection", "features": feats}, f, sort_keys=True)

    # ---- Sentinel-1 supporting check ----
    sc = rdio.s1_scenes()
    def comp(lo, hi):
        g = [s for s in sc if lo <= s["date"] <= hi]
        vv, mk = [], []
        for s in g:
            a, _, m = rdio.read_s1(s["path"])
            vv.append(a); mk.append(m)
        return C.to_db(C.composite_linear(vv, mk)), [s["date"] for s in g]
    b_db, b_dates = comp(*S1_BASE)
    f_db, f_dates = comp(*S1_FINAL)
    diff = f_db - b_db
    w0, w1, q0, q1 = R.CTRL_WATER
    cd = diff[q0:q1, w0:w1]
    cd = cd[np.isfinite(cd)]
    sd = float(cd.std())
    changed = np.isfinite(diff) & (np.abs(diff) >= 3 * sd)
    base_water = aoir & np.isfinite(base) & (base >= t) & ~final
    s1 = {"baseline_passes": b_dates, "final_passes": f_dates, "control_water_sd_db": round(sd, 2), "threshold_db": round(3 * sd, 2),
          "footprint_cells_aoi_r": int(fa_final.sum()), "footprint_changed_share": float((changed & fa_final).sum() / max(fa_final.sum(), 1)),
          "other_baseline_water_cells_aoi_r": int(base_water.sum()), "other_baseline_water_changed_share": float((changed & base_water).sum() / max(base_water.sum(), 1)),
          "footprint_mean_change_db": float(np.nanmean(diff[fa_final])) if fa_final.any() else None,
          "control_water_mean_change_db": float(cd.mean())}
    json.dump(s1, open(f"{OUT}/s1_check.json", "w", encoding="utf-8", newline="\n"), indent=1, sort_keys=True)

    # ---- descriptive surface state of session 1's flagged cells (no threshold; amendment A2 item 3) ----
    cwm, clm = R.box_mask(R.CTRL_WATER), R.box_mask(R.CTRL_LAND[0]) | R.box_mask(R.CTRL_LAND[1])
    srows = []
    for k, o in sorted(Rn["use"].items()):
        m = Rn["arrs"][k]
        def med(mask):
            v = m[mask & np.isfinite(m)]
            return (f"{np.median(v):.3f}", len(v)) if len(v) else ("", 0)
        a, na = med(flag_aoir); b, nb = med(cwm); c_, nc = med(clm)
        srows.append({"date": k[0], "period": "baseline" if k[0] <= R.FAMILIES[FAM][1] else "after", "median_index_session1_flagged_cells_aoi_r": a,
                      "clear_cells_session1_flagged": na, "median_index_control_water": b, "median_index_control_land": c_, "clear_cells_control_land": nc})
    with open(f"{OUT}/surface_state_s2.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(srows[0].keys()), lineterminator="\n")
        w.writeheader(); w.writerows(srows)
    s1rows = []
    for s_ in sc:
        if not ("2025-09-01" <= s_["date"] <= "2026-11-02"):
            continue
        a, _, mk = rdio.read_s1(s_["path"])
        db = C.to_db(np.maximum(a, C.FLOOR))
        def med1(mask):
            v = db[mask & mk & np.isfinite(db)]
            return f"{np.median(v):.2f}" if len(v) else ""
        s1rows.append({"date": s_["date"], "platform": s_["platform"], "median_vv_db_session1_flagged_cells_aoi_r": med1(flag_aoir),
                       "median_vv_db_control_water": med1(cwm), "median_vv_db_control_land": med1(clm)})
    with open(f"{OUT}/surface_state_s1.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(s1rows[0].keys()), lineterminator="\n")
        w.writeheader(); w.writerows(s1rows)

    # ---- window outside AOI-R and summary ----
    ctx = {"observed_intersection_cells_aoi_r": obs_inter, "shift_median": float(np.median(sims)), "shift_p2_5": float(np.percentile(sims, 2.5)),
           "shift_p97_5": float(np.percentile(sims, 97.5)), "shift_max": int(sims.max()), "n_shifts": N_SHIFTS, "max_shift_cells": MAX_SHIFT,
           "shifts_at_least_observed": int((sims >= obs_inter).sum())}
    summ = {"params": {"T": t, "drop": drop, "min_cells": minc}, "selection_rule": Rn["sel"]["rule"], "months": months,
            "final_month": months[-1], "final_dates_used": Rn["used"][months[-1]],
            "final_cells_aoi_r": int(fa_final.sum()), "final_ha_aoi_r_approx": ha_round(int(fa_final.sum())),
            "final_cells_window": int(final.sum()), "final_ha_window_approx": ha_round(int(final.sum())),
            "session1_flagged_cells_aoi_r": int(flag_aoir.sum()), "session1_flagged_cells_window": int(flag.sum()),
            "origin_classes_aoi_r": origin, "time_order_of_intersection_cells": order, "shift_context": ctx,
            "usable_after_dates": int(sum(1 for k in Rn["use"] if k[0] > R.FAMILIES[FAM][1])),
            "usable_baseline_dates": sorted(k[0] for k in Rn["use"] if R.FAMILIES[FAM][0] <= k[0] <= R.FAMILIES[FAM][1]),
            "post_hoc": []}
    json.dump(summ, open(f"{OUT}/summary.json", "w", encoding="utf-8", newline="\n"), indent=1, sort_keys=True)
    print(open(f"{OUT}/months.csv", encoding="utf-8").read())
    print(json.dumps(summ, indent=1)[:2500])


if __name__ == "__main__":
    main()

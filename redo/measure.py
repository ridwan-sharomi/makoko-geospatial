"""The measurement: cleared cells for each (baseline, after composite) pair, areas, distance to the OSM power line, polygons.
Reads all S1 scenes (hash-checked) and the pre-registered parameters chosen in redo/results/clearing/selection.json.
Writes redo/results/clearing/: pairs_periods.csv, flagged_final_cells.csv, flagged_polygons.geojson, distance_to_line.csv,
control_level.csv, summary.json. Deterministic. Run: python -I redo/measure.py"""
import csv
import datetime
import json
import os
import sys
import numpy as np
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from redo import rdio, clearing as C, accuracy as A

OUT = "redo/results/clearing"
BASE_END = "2025-10-31"
HALF_WIDTHS = (10, 20, 30, 100)   # 100 m is post hoc: the figure reported in the press, not pre-registered


def approx_ha(cells):
    """Area approximately, to the nearest 0.5 ha (R24). One cell = 10 m x 10 m = 0.01 ha."""
    return round(cells * 0.01 * 2) / 2


def power_lines():
    from pyproj import Transformer
    from shapely.geometry import LineString
    tr = Transformer.from_crs(4326, 32631, always_xy=True)
    js = json.load(open("C:/makoko_distance/mk_data/osm_redo/overpass_power.json", encoding="utf-8"))
    lines = []
    for e in sorted(js["elements"], key=lambda e: e["id"]):
        if e["type"] == "way" and e.get("tags", {}).get("power") == "line":
            lines.append(LineString([tr.transform(p["lon"], p["lat"]) for p in e["geometry"]]))
    return lines


def cell_centres(mask):
    rr, cc = np.nonzero(mask)
    return cc, rr, 541520 + 10 * cc + 5, 720280 - 10 * rr - 5


def distances(mask, lines):
    from shapely.geometry import Point
    cc, rr, xs, ys = cell_centres(mask)
    d = np.array([min(l.distance(Point(x, y)) for l in lines) for x, y in zip(xs, ys)]) if len(xs) else np.array([])
    return cc, rr, d


def polygons(mask):
    from shapely.geometry import box
    from shapely.ops import unary_union
    cc, rr, xs, ys = cell_centres(mask)
    if not len(xs):
        return None
    return unary_union([box(x - 5, y - 5, x + 5, y + 5) for x, y in zip(xs, ys)])


def to_wgs(geom):
    from pyproj import Transformer
    from shapely.ops import transform
    tr = Transformer.from_crs(32631, 4326, always_xy=True)
    return transform(lambda x, y, z=None: tr.transform(x, y), geom)  # noqa: shapely.ops.transform is deprecated but gives the same result here


def geojson_geom(g):
    from shapely.geometry import mapping

    def rnd(o):
        if isinstance(o, (list, tuple)):
            return [rnd(i) for i in o]
        return round(o, 6)
    m = mapping(g)
    return {"type": m["type"], "coordinates": rnd(m["coordinates"])}


def wcsv(name, rs):
    with open(f"{OUT}/{name}", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rs[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rs)


def compute(scenes, drop, minc):
    """All flag maps for the target pairs. Returns a dict used by measure, figures and labels."""
    base = [s for s in scenes if s["date"] <= BASE_END][-3:]
    aft = [s for s in scenes if s["date"] > BASE_END]
    groups = C.group_by_n(aft, 3)
    cache = {}

    def get(s):
        if s["path"] not in cache:
            cache[s["path"]] = rdio.read_s1(s["path"])
        return cache[s["path"]]
    bl = [get(s) for s in base]
    b_db = C.to_db(C.composite_linear([x[0] for x in bl], [x[2] for x in bl]))
    tb = C.t_built(b_db)
    built = np.isfinite(b_db) & (b_db >= tb)
    a_dbs, flags = [], []
    for g in groups:
        sc = [get(s) for s in g]
        a_db = C.to_db(C.composite_linear([x[0] for x in sc], [x[2] for x in sc]))
        a_dbs.append(a_db)
        flags.append(C.cleared(b_db, a_db, tb, drop, minc))
    return {"base": base, "groups": groups, "b_db": b_db, "t_built": tb, "built": built, "a_dbs": a_dbs, "flags": flags}


def main():
    sel = json.load(open(f"{OUT}/selection.json", encoding="utf-8"))
    drop, minc = sel["drop_db"], sel["min_cells"]
    R = compute(rdio.s1_scenes(), drop, minc)
    base, groups, b_db, tb, built, a_dbs, flags = (R[k] for k in ("base", "groups", "b_db", "t_built", "built", "a_dbs", "flags"))
    aoi = A.box_mask(A.AOI)
    ctrl = A.control_mask()
    lines = power_lines()
    water = np.isfinite(b_db) & (b_db < tb - 3)
    water[:, :300] = False
    rows, ctrl_rows = [], []
    prev = np.zeros_like(built)
    for gi, g in enumerate(groups):
        f, a_db = flags[gi], a_dbs[gi]
        plats = "+".join(sorted({s["platform"] for s in g}))
        rows.append({"period": gi + 1, "before_first": base[0]["date"], "before_last": base[-1]["date"],
                     "after_first": g[0]["date"], "after_last": g[-1]["date"], "after_scenes": len(g), "span": (datetime.date.fromisoformat(g[-1]["date"]) - datetime.date.fromisoformat(g[0]["date"])).days + 1, "platforms": plats,
                     "flagged_window": int(f.sum()), "flagged_aoi": int((f & aoi).sum()),
                     "flagged_outside_aoi_in_window": int((f & ~aoi & ~ctrl).sum()),
                     "flagged_control": int((f & ctrl).sum()), "built_control_cells": int((built & ctrl).sum()),
                     "new_in_aoi_vs_previous": int((f & ~prev & aoi).sum()), "dropped_in_aoi_vs_previous": int((prev & ~f & aoi).sum()),
                     "ha_aoi_approx": approx_ha(int((f & aoi).sum())), "ha_window_approx": approx_ha(int(f.sum()))})
        ctrl_rows.append({"period": gi + 1, "after_first": g[0]["date"], "platforms": plats,
                          "control_built_mean_db_after": round(float(np.nanmean(a_db[built & ctrl])), 3),
                          "control_built_mean_db_before": round(float(np.nanmean(b_db[built & ctrl])), 3),
                          "lagoon_water_mean_db_after": round(float(np.nanmean(a_db[water])), 3),
                          "lagoon_water_mean_db_before": round(float(np.nanmean(b_db[water])), 3)})
        prev = f
    final = flags[-1]
    os.makedirs(OUT, exist_ok=True)
    wcsv("pairs_periods.csv", rows)
    wcsv("control_level.csv", ctrl_rows)
    first = np.zeros(built.shape, int)
    for gi in range(len(flags) - 1, -1, -1):
        first[flags[gi]] = gi + 1
    cc, rr, d = distances(final, lines)
    cells = [{"col": int(c), "row": int(r), "easting_m": 541520 + 10 * int(c) + 5, "northing_m": 720280 - 10 * int(r) - 5,
              "in_aoi": int(aoi[r, c]), "first_period_flagged": int(first[r, c]), "dist_to_line_m": round(float(x), 1)}
             for c, r, x in zip(cc, rr, d)]
    cells.sort(key=lambda x: (x["row"], x["col"]))
    if cells:
        wcsv("flagged_final_cells.csv", cells)
    dist_rows = []
    for tag, m in (("aoi", final & aoi), ("window_excluding_controls", final & ~ctrl)):
        _, _, dd = distances(m, lines)
        rec = {"scope": tag, "cells": int(len(dd))}
        if len(dd):
            rec.update({"min_m": round(float(dd.min()), 1), "median_m": round(float(np.median(dd)), 1),
                        "p90_m": round(float(np.percentile(dd, 90)), 1), "max_m": round(float(dd.max()), 1)})
            for hw in HALF_WIDTHS:
                rec[f"cells_beyond_{hw}m"] = int((dd > hw).sum())
                rec[f"max_beyond_{hw}m_corridor"] = round(float(max(dd.max() - hw, 0)), 1)
        dist_rows.append(rec)
    keys = sorted({k for r in dist_rows for k in r}, key=lambda k: (k not in ("scope", "cells"), k))
    with open(f"{OUT}/distance_to_line.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys, lineterminator="\n")
        w.writeheader()
        w.writerows(dist_rows)
    feats = []
    for gi, f in enumerate(flags):
        for scope, m in (("aoi", f & aoi), ("window_excluding_controls", f & ~ctrl)):
            g = polygons(m)
            if g is None:
                continue
            feats.append({"type": "Feature", "properties": {
                "period": gi + 1, "scope": scope, "kind": "cumulative_vs_baseline",
                "before": f"{base[0]['date']}..{base[-1]['date']}", "after": f"{groups[gi][0]['date']}..{groups[gi][-1]['date']}",
                "cells": int(m.sum())}, "geometry": geojson_geom(to_wgs(g))})
    json.dump({"type": "FeatureCollection", "name": "flagged_area_cumulative_vs_baseline",
               "crs_note": "WGS84 lon/lat; 10 m cells merged; indicative only, see limits", "features": feats},
              open(f"{OUT}/flagged_polygons.geojson", "w", encoding="utf-8", newline="\n"), sort_keys=True)
    ever = np.any(np.stack(flags), 0)
    summ = {"parameters": {"drop_db": drop, "min_cells": minc, "t_built_db": round(tb, 3), "half_widths_assumed_m": list(HALF_WIDTHS)},
            "baseline": [s["date"] for s in base], "after_groups": [[s["date"] for s in g] for g in groups],
            "final": {"cells_window": int(final.sum()), "cells_aoi": int((final & aoi).sum()),
                      "ha_aoi_approx": approx_ha(int((final & aoi).sum())), "ha_window_approx": approx_ha(int(final.sum()))},
            "post_hoc_persistence_aoi": {"note": "descriptive only, not pre-registered: of the cells flagged in the final pair, how many were flagged in at least k of the 9 period pairs",
                                         **{f"final_cells_flagged_in_at_least_{k}_periods": int((final & aoi & (np.sum(np.stack(flags), 0) >= k)).sum()) for k in (3, 5, 7)}},
            "flagged_in_some_period_but_not_final_aoi": int((ever & ~final & aoi).sum()),
            "built_cells_aoi_before": int((built & aoi).sum()), "built_cells_window_before": int(built.sum())}
    json.dump(summ, open(f"{OUT}/summary.json", "w", encoding="utf-8", newline="\n"), indent=1, sort_keys=True)
    print(json.dumps(summ, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()

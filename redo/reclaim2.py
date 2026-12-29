"""Reclamation footprint (session 2): pure functions plus the S2 loader. No network, no clock; randomness only from explicit seeds.
Pre-registered in redo/PREREG_RECLAMATION.md.

  mndwi(green_dn, swir_dn)            reflectance = DN * 0.0001 - 0.1 (offset from the saved catalogue), MNDWI = (g - s) / (g + s)
  baseline(arrays)                    per-cell median over the usable baseline dates (at least 2 valid values)
  footprint(base, after_list, T, drop, min_cells, persist)
        a cell is flagged when it is land-like (MNDWI < T) in at least 2 of the last up-to-3 usable after dates and on its most
        recent valid one, it is less water-like than in the baseline by at least `drop`, and it is in an 8-connected group of at
        least `min_cells` such cells."""
import sys
import numpy as np
from scipy import ndimage

sys.path.insert(0, ".")
from redo import rdio  # noqa: E402

SCALE, OFFSET = 1e-4, -0.1
W, H = rdio.W, rdio.H
AOI_R = (100, 330, 100, 360)                 # cols [c0, c1), rows [r0, r1)
CTRL_WATER = (345, 420, 20, 470)
CTRL_LAND = ((0, 100, 100, 330), (0, 110, 360, 480))
GRID_T = (-0.15, -0.25, -0.35, -0.45, -0.55)     # land-like when the relative index is below T (amendment A1)
GRID_DROP = (0.10, 0.20, 0.30)
GRID_MIN = (4, 9, 25)
MIN_AFTER_DATES = 2
LAST_N = 3
CLEAR_MIN_AOI = 0.5
MIN_REF_CELLS = 2000                        # clear control-water cells needed to normalise a date (amendment A1)
MIN_LAND_POOL = 500                         # answer key only: clear control-land cells needed to draw land values
FAMILIES = {          # name: (baseline from, baseline to, first month, last month, role)
    "V1": ("2023-12-01", "2024-02-29", "2024-03", "2025-02", "validation"),
    "V2": ("2024-03-01", "2024-05-31", "2024-06", "2025-05", "validation"),
    "H1": ("2024-06-01", "2024-08-31", "2024-09", "2025-08", "held-out"),
    "H2": ("2024-09-01", "2024-11-30", "2024-12", "2025-11", "held-out"),
    "T": ("2025-09-01", "2025-11-30", "2025-12", "2026-11", "target"),
}


def box_mask(box):
    c0, c1, r0, r1 = box
    m = np.zeros((H, W), bool)
    m[r0:r1, c0:c1] = True
    return m


def reflect(dn, offset=OFFSET):
    """Reflectance from digital numbers; DN 0 (no data) becomes NaN."""
    dn = np.asarray(dn, dtype="float64")
    return np.where(dn > 0, dn * SCALE + offset, np.nan)


def mndwi_refl(g, s):
    """MNDWI from reflectance arrays; NaN where either is missing or the sum is not positive."""
    with np.errstate(invalid="ignore", divide="ignore"):
        den = g + s
        return np.where(np.isfinite(den) & (den > 0), (g - s) / den, np.nan)


def mndwi(g_dn, s_dn, offset=OFFSET):
    return mndwi_refl(reflect(g_dn, offset), reflect(s_dn, offset))


def baseline(arrays, min_valid=2):
    """Per-cell median over arrays (NaN = missing); NaN where fewer than min_valid values."""
    a = np.stack(arrays)
    n = np.isfinite(a).sum(0)
    with np.errstate(all="ignore"):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            med = np.nanmedian(a, axis=0)
    return np.where(n >= min_valid, med, np.nan)


def _group_filter(raw, min_cells):
    if min_cells <= 1:
        return raw
    lab, n = ndimage.label(raw, structure=np.ones((3, 3)))
    if n == 0:
        return raw
    size = ndimage.sum(raw, lab, index=np.arange(1, n + 1))
    return np.concatenate([[False], size >= min_cells])[lab]


def after_stats(after_list):
    """Quantities of the last LAST_N usable after arrays that do not depend on the thresholds (so a grid can reuse them)."""
    if len(after_list) < MIN_AFTER_DATES:
        return None
    import warnings
    a = np.stack(after_list[-LAST_N:])
    valid = np.isfinite(a)
    recent = np.full(a.shape[1:], np.nan)             # most recent valid value of each cell
    for k in range(a.shape[0]):
        recent = np.where(valid[k], a[k], recent)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        med = np.nanmedian(a, axis=0)
    return {"a": a, "valid": valid, "recent": recent, "med": med}


def footprint(base, after_list, t, drop, min_cells, persist=True, need_baseline=True, origin="water"):
    """Boolean footprint for one month-end. after_list: usable after arrays, oldest first (the last LAST_N are used)."""
    return footprint_from(base, after_stats(after_list), t, drop, min_cells, persist, need_baseline, origin)


def footprint_from(base, st, t, drop, min_cells, persist=True, need_baseline=True, origin="water"):
    """origin: 'water' = only cells whose baseline was open water (baseline >= t; the headline rule, amendment A2), 'mixed' = baseline below t
    (reported separately, not a reclamation measure), 'any' = the first pre-registered rule."""
    if st is None:
        return np.zeros(base.shape, bool)
    a, valid, recent, med = st["a"], st["valid"], st["recent"], st["med"]
    with np.errstate(invalid="ignore"):
        land = valid & (a < t)
        recent_land = np.isfinite(recent) & (recent < t)
    nland, nvalid = land.sum(0), valid.sum(0)
    if persist:
        ok = (nvalid >= MIN_AFTER_DATES) & (nland >= 2) & recent_land
    else:                                           # (wrong version used by the test) only the newest value
        ok = recent_land
    with np.errstate(invalid="ignore"):
        chg = (base - med >= drop) if need_baseline else np.isfinite(med)
    raw = ok & chg & np.isfinite(base)
    with np.errstate(invalid="ignore"):
        if origin == "water":
            raw &= base >= t
        elif origin == "mixed":
            raw &= base < t
    return _group_filter(raw, min_cells)


# ---------------- loader ----------------
def load_obs(date_from="2023-12-01", date_to="2026-12-31"):
    """List of dicts sorted by date: item, date, g, s (reflectance float32), clear (bool). Items without green, SWIR and SCL are
    returned separately as `skipped` ({item, date}). Only hash-checked saved files are read (redo/reuse_check.py)."""
    items = rdio.s2_items()
    obs, skipped = [], []
    for k, v in sorted(items.items(), key=lambda kv: (kv[1]["date"], kv[0])):
        if not (date_from <= v["date"] <= date_to):
            continue
        if not all(a in v["files"] for a in ("green", "swir16", "scl")):
            skipped.append({"item": k, "date": v["date"]})
            continue
        g, s, scl = rdio.read_s2(v, "green"), rdio.read_s2(v, "swir16"), rdio.read_s2(v, "scl")
        if g is None or s is None or scl is None:
            skipped.append({"item": k, "date": v["date"]})
            continue
        clear = ~np.isin(scl, rdio.MASKED_SCL) & (g > 0) & (s > 0)
        obs.append({"item": k, "date": v["date"], "g": reflect(g).astype("float32"), "s": reflect(s).astype("float32"), "clear": clear})
    return obs, skipped


def date_quality(o):
    """(clear share of AOI-R, median MNDWI over clear control-water cells, number of those cells)."""
    c0, c1, r0, r1 = AOI_R
    share = float(o["clear"][r0:r1, c0:c1].mean())
    w0, w1, q0, q1 = CTRL_WATER
    m = mndwi_refl(o["g"], o["s"])[q0:q1, w0:w1]
    ok = o["clear"][q0:q1, w0:w1] & np.isfinite(m)
    return share, (float(np.median(m[ok])) if ok.any() else float("nan")), int(ok.sum())


def land_pool_size(o):
    n = 0
    for c0, c1, r0, r1 in CTRL_LAND:
        n += int((o["clear"][r0:r1, c0:c1] & np.isfinite(o["g"][r0:r1, c0:c1]) & np.isfinite(o["s"][r0:r1, c0:c1])).sum())
    return n


def usable_dates(obs):
    """Rule of the amended pre-registration. Returns ({item: reason or 'usable'}, {item: (share, water reference, cells)})."""
    q = {o["item"]: date_quality(o) for o in obs}
    out = {}
    for o in obs:
        sh, w, n = q[o["item"]]
        if sh < CLEAR_MIN_AOI:
            out[o["item"]] = "cloud (less than 50% of AOI-R clear)"
        elif n < MIN_REF_CELLS:
            out[o["item"]] = "water reference too small (under 2000 clear control-water cells)"
        else:
            out[o["item"]] = "usable"
    return out, q


def rel_index(o, ref):
    """Relative index: MNDWI minus the date's control-water median; NaN where not clear."""
    return np.where(o["clear"], mndwi_refl(o["g"], o["s"]) - ref, np.nan)


def month_ends(first, last):
    """['YYYY-MM', ...] inclusive."""
    y, m = int(first[:4]), int(first[5:])
    out = []
    while f"{y}-{m:02d}" <= last:
        out.append(f"{y}-{m:02d}")
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def family_stats(arrs_by_date, fam):
    """(baseline, {month: after_stats}, {month: [dates used]}) for a family: the part of run_family that does not depend on the grid."""
    b0, b1, m0, m1, _ = FAMILIES[fam]
    keys = sorted(arrs_by_date)
    base_keys = [k for k in keys if b0 <= k[0] <= b1]
    if not base_keys:
        return None, {}, {}
    base = baseline([arrs_by_date[k] for k in base_keys])
    stats, used = {}, {}
    for mo in month_ends(m0, m1):
        after = [k for k in keys if b1 < k[0] and k[0][:7] <= mo]
        used[mo] = [k[0] for k in after[-LAST_N:]]
        stats[mo] = after_stats([arrs_by_date[k] for k in after])
    return base, stats, used


def run_family(arrs_by_date, fam, params, crop=None):
    """arrs_by_date: {date: MNDWI array} of usable dates (dates may repeat: key (date, item)). Returns
    ({month: footprint}, baseline, {month: [dates used]}). Month-end footprints use usable after dates up to the month end."""
    b0, b1, m0, m1, _ = FAMILIES[fam]
    t, drop, minc = params
    keys = sorted(arrs_by_date)
    base_keys = [k for k in keys if b0 <= k[0] <= b1]
    if not base_keys:
        return {}, None, {}
    base = baseline([arrs_by_date[k] for k in base_keys])
    out, used = {}, {}
    for mo in month_ends(m0, m1):
        after = [k for k in keys if b1 < k[0] and k[0][:7] <= mo]
        used[mo] = [k[0] for k in after[-LAST_N:]]
        out[mo] = footprint(base, [arrs_by_date[k] for k in after], t, drop, minc)
    return out, base, used

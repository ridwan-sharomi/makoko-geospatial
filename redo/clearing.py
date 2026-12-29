"""Clearing detection: pure functions (no network, no clock; randomness only from an explicit seed).

Method (pre-registered in redo/PREREG_CLEARING.md):
  composite(scenes): mean linear VV power over the scenes, then a 3 x 3 box mean, then dB.
  A cell is 'cleared' for a (before, after) pair when
      before_db >= T_BUILT   (it showed built-up backscatter before)
      after_db  <= before_db - DROP  and after_db < T_BUILT   (it fell by DROP dB and is no longer built-up)
  and it belongs to an 8-connected group of at least MIN_CELLS such cells.
T_BUILT is computed from the data (Otsu split of the baseline dB values, see t_built); DROP and MIN_CELLS are chosen on
validation pairs (redo/calibrate.py)."""
import numpy as np
from scipy import ndimage

BOX = 3
FLOOR = 1e-4          # linear power, -40 dB


def composite_linear(vv_list, mask_list):
    """Mean linear VV over scenes and a 3x3 box mean. Cells outside any scene's data mask are NaN."""
    stack = np.stack(vv_list).astype("float64")
    ok = np.all(np.stack(mask_list), 0) & np.all(np.isfinite(stack), 0)
    stack = np.maximum(stack, FLOOR)       # exact zeros are below the noise floor over calm water: floored at -40 dB, not dropped
    m = np.where(ok, stack.mean(0), np.nan)
    # NaN-aware box mean: a cell is valid only if its whole 3 x 3 neighbourhood is valid
    k = np.ones((BOX, BOX))
    val = np.where(ok, m, 0.0)
    s = ndimage.convolve(val, k, mode="nearest")
    c = ndimage.convolve(ok.astype(float), k, mode="nearest")
    out = np.where(c == BOX * BOX, s / (BOX * BOX), np.nan)
    return out


def to_db(lin):
    with np.errstate(divide="ignore", invalid="ignore"):
        return 10 * np.log10(np.where(lin > 0, lin, np.nan))


def otsu(values, bins=256):
    v = values[np.isfinite(values)]
    hist, edges = np.histogram(v, bins=bins)
    mid = (edges[:-1] + edges[1:]) / 2
    w0 = np.cumsum(hist)
    w1 = w0[-1] - w0
    m0 = np.cumsum(hist * mid) / np.maximum(w0, 1)
    m1 = (np.sum(hist * mid) - np.cumsum(hist * mid)) / np.maximum(w1, 1)
    between = w0 * w1 * (m0 - m1) ** 2
    return float(mid[int(np.argmax(between))])


def t_built(baseline_db):
    """Water / built-up split of the baseline composite (whole window): Otsu threshold in dB."""
    return otsu(baseline_db.ravel())


def cleared(before_db, after_db, t_built_db, drop_db, min_cells):
    """Boolean map of cleared cells for one pair (see module docstring)."""
    with np.errstate(invalid="ignore"):
        raw = (before_db >= t_built_db) & (after_db <= before_db - drop_db) & (after_db < t_built_db)
    raw &= np.isfinite(before_db) & np.isfinite(after_db)
    if min_cells <= 1:
        return raw
    lab, n = ndimage.label(raw, structure=np.ones((3, 3)))
    if n == 0:
        return raw
    size = ndimage.sum(raw, lab, index=np.arange(1, n + 1))
    keep = np.concatenate([[False], size >= min_cells])
    return keep[lab]


def group_by_n(scenes, n):
    """Consecutive groups of n scenes (the last group takes any remainder if it would otherwise be shorter than n)."""
    g = [scenes[i:i + n] for i in range(0, len(scenes), n)]
    if len(g) > 1 and len(g[-1]) < n:
        g[-2] = g[-2] + g[-1]
        g.pop()
    return g

"""Pick the Sentinel-2 item for a picture: the clearest item in a date range (clear share measured in a box by the SCL layer).
Deterministic: ties go to the later date, then the id."""
import numpy as np
from redo import rdio


def clear_share(item, box):
    scl = rdio.read_s2(item, "scl")
    if scl is None:
        return None
    c0, c1, r0, r1 = box
    return float((~np.isin(scl[r0:r1, c0:c1], rdio.MASKED_SCL)).mean())


def pick(items, lo, hi, box, need=("green", "swir16", "scl")):
    """(item id, date, clear share) of the clearest item with date in [lo, hi] that has all assets; None if there is none."""
    best = None
    for k, v in sorted(items.items()):
        if not (lo <= v["date"] <= hi) or any(a not in v["files"] for a in need):
            continue
        try:
            cs = clear_share(v, box)
            if cs is None or rdio.read_s2(v, "green") is None or rdio.read_s2(v, "swir16") is None:
                continue
        except Exception:
            continue
        key = (round(cs, 4), v["date"], k)
        if best is None or key > best[0]:
            best = (key, k, v["date"], cs)
    return None if best is None else (best[1], best[2], best[3])


def false_colour(item, box=None):
    """float RGB (SWIR in red, green in green and blue), percentile-stretched on the cropped box."""
    g = rdio.read_s2(item, "green").astype(float)
    s = rdio.read_s2(item, "swir16").astype(float)
    if box:
        c0, c1, r0, r1 = box
        g, s = g[r0:r1, c0:c1], s[r0:r1, c0:c1]

    def st(a):
        lo, hi = np.percentile(a, [2, 98])
        return np.clip((a - lo) / max(hi - lo, 1e-9), 0, 1)
    return np.dstack([st(s), st(g), st(g)])

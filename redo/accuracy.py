"""Answer-key machinery (R17 to R19, R21): pair families, control boxes, synthetic clearing. Pure given a seed."""
import numpy as np
from redo import clearing as C

W, H = 427, 501
AOI = (130, 250, 165, 310)           # cols [c0, c1), rows [r0, r1)
CONTROLS = {"A": (0, 100, 100, 330), "B": (0, 110, 360, 480)}
GRID_DROP = (3, 4, 5, 6, 8)
GRID_MIN = (1, 4, 9)
SIZES = (3, 5, 8)
BLOCKS_PER_SIZE = 12
MARGIN = 4


def box_mask(box):
    c0, c1, r0, r1 = box
    m = np.zeros((H, W), bool)
    m[r0:r1, c0:c1] = True
    return m


def control_mask():
    return box_mask(CONTROLS["A"]) | box_mask(CONTROLS["B"])


def families(scenes, base_years):
    """{year: (baseline scenes, [after groups])}. Baseline = last 3 scenes on or before 31 Oct of the year; after scenes run
    from the next scene to 31 Oct of the following year (inclusive), in groups of 3 (remainder merged)."""
    out = {}
    for y in base_years:
        base = [s for s in scenes if s["date"] <= f"{y}-10-31"][-3:]
        last = base[-1]["date"]
        aft = [s for s in scenes if last < s["date"] <= f"{y + 1}-10-31"]
        out[y] = (base, C.group_by_n(aft, 3))
    return out


def place_blocks(built, seed):
    """Non-overlapping square blocks inside the control boxes, every cell built-up before. Returns [(size, r, c)]."""
    rng = np.random.default_rng(seed)
    ctrl = control_mask()
    ok_cells = built & ctrl
    taken = np.zeros((H, W), bool)
    blocks = []
    for size in sorted(SIZES, reverse=True):
        n = 0
        tries = 0
        while n < BLOCKS_PER_SIZE and tries < 20000:
            tries += 1
            r = int(rng.integers(0, H - size)); c = int(rng.integers(0, W - size))
            if not ok_cells[r:r + size, c:c + size].all():
                continue
            if taken[max(0, r - MARGIN):r + size + MARGIN, max(0, c - MARGIN):c + size + MARGIN].any():
                continue
            taken[r:r + size, c:c + size] = True
            blocks.append((size, r, c))
            n += 1
    return sorted(blocks)


def block_mask(blocks, size=None):
    m = np.zeros((H, W), bool)
    for s, r, c in blocks:
        if size is None or s == size:
            m[r:r + s, c:c + s] = True
    return m


def inject(vv, blocks, water_pool, kind, rng):
    """Copy of one scene's linear VV with the block cells replaced ('full': random water values; 'partial': x 0.25)."""
    out = vv.copy()
    m = block_mask(blocks)
    if kind == "full":
        out[m] = rng.choice(water_pool, size=int(m.sum()))
    elif kind == "partial":
        out[m] = out[m] * 0.25
    else:
        raise ValueError(kind)
    return out


def score(flag, blocks, built_ctrl, injected_any):
    """Counts for one flagged map: false detections in control cells outside blocks, injected cells found, blocks found."""
    ctrl = control_mask()
    outside = ctrl & ~injected_any
    fp = int((flag & outside & built_ctrl).sum())
    den = int((outside & built_ctrl).sum())
    res = {"fp": fp, "built_cells": den}
    for size in SIZES:
        bm = block_mask(blocks, size)
        res[f"inj_{size}"] = int(bm.sum()); res[f"hit_{size}"] = int((flag & bm).sum())
        nb = found = 0
        for s, r, c in blocks:
            if s == size:
                nb += 1
                found += int(flag[r:r + s, c:c + s].mean() >= 0.5)
        res[f"blocks_{size}"] = nb; res[f"found_{size}"] = found
    return res

"""Label sample (R10 to R14; amendment A3 of the pre-registration: the headline footprint in AOI-R is empty, so the sample is of session 1's
flagged cells in AOI-R and of cells that were open water in the baseline), shown blind (no group) as S2 before | after chips.
Sampling: fixed seed, cells at least 8 cells (Chebyshev) apart. Chips: SWIR (red) over green (cyan) false colour with a fixed stretch
(red = SWIR reflectance / 0.30, green and blue = green reflectance / 0.20); the dates are written on each tile.
Writes redo/results/reclamation/labels/: chips_01.png.., label_sheet.csv (labels blank for me and for the user), label_key.csv (which cells
were flagged; do not open before labelling). Labels, for the cell at the centre of the RIGHT (after) chip: L = looks like land, bare ground, fill or structures;
W = looks like water; U = unclear (cloud, haze, no clear picture). Run: python -I redo/labels_reclaim.py"""
import csv
import datetime as dt
import os
import sys
import numpy as np
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from PIL import Image, ImageDraw, ImageFont
from redo import reclaim2 as R, measure_reclaim as M

OUT = "redo/results/reclamation/labels"
N_EACH = 30
SEED = 888
SEP = 8
HALF = 12
Z = 6
FONT = ImageFont.load_default(size=14)


def fc(o):
    g, s = np.nan_to_num(o["g"], nan=0.0), np.nan_to_num(o["s"], nan=0.0)
    return np.dstack([np.clip(s / 0.30, 0, 1), np.clip(g / 0.20, 0, 1), np.clip(g / 0.20, 0, 1)])


def clearest(Rn, lo, hi):
    """(key, clear share of AOI-R) of the usable date in [lo, hi] with the largest AOI-R clear share; ties go to the later date."""
    best = None
    for k, o in sorted(Rn["use"].items()):
        if lo <= k[0] <= hi:
            sh = Rn["q"][o["item"]][0]
            key = (round(sh, 4), k[0], k[1])
            if best is None or key > best[0]:
                best = (key, k)
    return None if best is None else (best[1], best[0][0])


def sample(mask, n, rng, taken):
    rr, cc = np.nonzero(mask)
    out = []
    for i in rng.permutation(len(rr)):
        r, c = int(rr[i]), int(cc[i])
        if c < HALF or r < HALF or c >= R.W - HALF or r >= R.H - HALF:
            continue
        if all(max(abs(c - c2), abs(r - r2)) >= SEP for c2, r2 in taken + out):
            out.append((c, r))
            if len(out) == n:
                break
    return out


def chip(rgb, c, r):
    a = rgb[r - HALF:r + HALF + 1, c - HALF:c + HALF + 1]
    im = Image.fromarray((a * 255).astype("uint8")).resize((a.shape[1] * Z, a.shape[0] * Z), Image.NEAREST)
    d = ImageDraw.Draw(im)
    m = HALF * Z + Z // 2
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        d.line([(m + dx * 18, m + dy * 18), (m + dx * 30, m + dy * 30)], fill=(255, 255, 0), width=2)
    return im


def pictures(Rn):
    """(before key, after key, shares): the clearest usable baseline date and the clearest usable date of the last 6 weeks of data."""
    b0, b1 = R.FAMILIES["T"][0], R.FAMILIES["T"][1]
    last = max(k[0] for k in Rn["use"])
    lo = (dt.date.fromisoformat(last) - dt.timedelta(days=42)).isoformat()
    return clearest(Rn, b0, b1), clearest(Rn, lo, last)


def main():
    Rn = M.compute()
    t = Rn["params"][0]
    base = Rn["base"]
    s1flag, _ = M.flagged_session1()
    aoir = R.box_mask(R.AOI_R)
    rng = np.random.default_rng(SEED)
    fl = sample(s1flag & aoir, N_EACH, rng, [])          # group 1: session 1 flagged cells in AOI-R (the footprint itself is empty: amendment A3)
    un = sample(aoir & np.isfinite(base) & (base >= t) & ~s1flag, N_EACH, rng, fl)   # group 0: cells that were open water in the baseline
    cells = [(c, r, 1) for c, r in fl] + [(c, r, 0) for c, r in un]
    cells = [cells[i] for i in rng.permutation(len(cells))]
    (kb, sb), (ka, sa) = pictures(Rn)
    pb, pa = fc(Rn["use"][kb]), fc(Rn["use"][ka])
    os.makedirs(OUT, exist_ok=True)
    sheet = f"{OUT}/label_sheet.csv"
    if os.path.exists(sheet) and any(r["label_user"].strip() for r in csv.DictReader(open(sheet, encoding="utf-8"))):
        raise SystemExit("label_sheet.csv already holds the user's labels: not overwriting it")
    cw = (2 * HALF + 1) * Z
    tiles, rows, key = [], [], []
    clear_after = Rn["use"][ka]["clear"]
    for i, (c, r, f) in enumerate(cells):
        cid = f"R{i + 1:03d}"
        t_ = Image.new("RGB", (2 * cw + 10, cw + 22), (255, 255, 255))
        t_.paste(chip(pb, c, r), (0, 22)); t_.paste(chip(pa, c, r), (cw + 10, 22))
        ImageDraw.Draw(t_).text((2, 3), f"{cid}   left: S2 {kb[0]}   right: S2 {ka[0]}", fill=(0, 0, 0), font=FONT)
        tiles.append(t_)
        rows.append({"id": cid, "col": c, "row": r, "easting_m": 541520 + 10 * c + 5, "northing_m": 720280 - 10 * r - 5,
                     "after_cell_not_clear_by_scl": int(not clear_after[r, c]), "label_claude": "", "label_user": "", "note": ""})
        key.append({"id": cid, "group": "session1_flagged" if f else "baseline_open_water"})
    tw, th = tiles[0].size
    per = 12
    for k in range(0, len(tiles), per):
        part = tiles[k:k + per]
        im = Image.new("RGB", (tw * 2 + 10, (th + 6) * ((len(part) + 1) // 2)), (255, 255, 255))
        for j, t_ in enumerate(part):
            im.paste(t_, ((j % 2) * (tw + 10), (j // 2) * (th + 6)))
        im.save(f"{OUT}/chips_{k // per + 1:02d}.png")
    for nm, rs in (("label_sheet.csv", rows), ("label_key.csv", sorted(key, key=lambda x: x["id"]))):
        with open(f"{OUT}/{nm}", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rs[0].keys()), lineterminator="\n")
            w.writeheader(); w.writerows(rs)
    print(len(rows), "cells;", len(fl), "flagged sampled,", len(un), "unflagged; before", kb[0], f"{sb:.2f}", "after", ka[0], f"{sa:.2f}")


if __name__ == "__main__":
    main()

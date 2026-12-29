"""Label sample (R10 to R14): random cells, flagged and not flagged, shown blind (no flag status) as S2 before | after chips.
Sampling: fixed seed, cells at least 8 cells (Chebyshev) apart so that no two chips overlap much.
Writes redo/results/clearing/labels/: chips_01.png.. (montages), label_sheet.csv (blank labels for me and for the user),
label_key.csv (which cells were flagged; the labeller must not open it before labelling).
Labels: G = built-up pattern before, gone or much darker after (consistent with clearing); S = still built-up / no clear change;
U = unclear (cloud, no clear picture). Run: python -I redo/labels.py"""
import csv
import json
import os
import sys
import datetime as dt
import numpy as np
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from PIL import Image, ImageDraw, ImageFont
from redo import rdio, s2pick, accuracy as A
from redo import measure as M

OUT = "redo/results/clearing/labels"
N_EACH = 40
SEED = 777
SEP = 8
HALF = 12                 # chip is 25 x 25 cells
Z = 6
FONT = ImageFont.load_default(size=14)


def sample(mask, n, rng, taken):
    cc, rr = np.nonzero(mask.T)[0], np.nonzero(mask.T)[1]       # (col, row) pairs
    idx = rng.permutation(len(cc))
    out = []
    for i in idx:
        c, r = int(cc[i]), int(rr[i])
        if c < HALF or r < HALF or c >= A.W - HALF or r >= A.H - HALF:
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
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):          # four ticks around the cell, centre left clear
        d.line([(m + dx * 18, m + dy * 18), (m + dx * 30, m + dy * 30)], fill=(255, 255, 0), width=2)
    return im


def main():
    sel = json.load(open("redo/results/clearing/selection.json", encoding="utf-8"))
    R = M.compute(rdio.s1_scenes(), sel["drop_db"], sel["min_cells"])
    final, built = R["flags"][-1], R["built"]
    aoi = A.box_mask(A.AOI)
    rng = np.random.default_rng(SEED)
    fl = sample(final & aoi, N_EACH, rng, [])
    un = sample(built & aoi & ~final, N_EACH, rng, fl)
    cells = [(c, r, 1) for c, r in fl] + [(c, r, 0) for c, r in un]
    order = rng.permutation(len(cells))
    cells = [cells[i] for i in order]
    items = rdio.s2_items()
    box = A.AOI
    pb = s2pick.pick(items, "2025-10-01", "2025-11-10", box)
    g = R["groups"][-1]
    pa = None
    for pad in (6, 20, 40):
        d0 = (dt.date.fromisoformat(g[0]["date"]) - dt.timedelta(days=pad)).isoformat()
        d1 = (dt.date.fromisoformat(g[-1]["date"]) + dt.timedelta(days=pad)).isoformat()
        pa = s2pick.pick(items, d0, d1, box)
        if pa and pa[2] >= 0.5:
            break
    before = s2pick.false_colour(items[pb[0]])
    after = s2pick.false_colour(items[pa[0]])
    scl_a = rdio.read_s2(items[pa[0]], "scl")
    os.makedirs(OUT, exist_ok=True)
    sheet = f"{OUT}/label_sheet.csv"
    if os.path.exists(sheet) and any(r["label_user"].strip() for r in csv.DictReader(open(sheet, encoding="utf-8"))):
        raise SystemExit("label_sheet.csv already holds the user's labels: not overwriting it")
    per, rows, key = 12, [], []
    tiles = []
    for i, (c, r, f) in enumerate(cells):
        cid = f"L{i + 1:03d}"
        t = Image.new("RGB", (2 * (2 * HALF + 1) * Z + 10, (2 * HALF + 1) * Z + 22), (255, 255, 255))
        t.paste(chip(before, c, r), (0, 22)); t.paste(chip(after, c, r), ((2 * HALF + 1) * Z + 10, 22))
        d = ImageDraw.Draw(t)
        d.text((2, 3), f"{cid}   left: S2 {pb[1]}   right: S2 {pa[1]}", fill=(0, 0, 0), font=FONT)
        tiles.append(t)
        cloud = bool(np.isin(scl_a[r, c], rdio.MASKED_SCL))
        rows.append({"id": cid, "col": c, "row": r, "easting_m": 541520 + 10 * c + 5, "northing_m": 720280 - 10 * r - 5,
                     "after_cell_cloud_by_scl": int(cloud), "label_claude": "", "label_user": "", "note": ""})
        key.append({"id": cid, "flagged_by_radar": f})
    tw, th = tiles[0].size
    for k in range(0, len(tiles), per):
        part = tiles[k:k + per]
        sheet = Image.new("RGB", (tw * 2 + 10, (th + 6) * ((len(part) + 1) // 2)), (255, 255, 255))
        for j, t in enumerate(part):
            sheet.paste(t, ((j % 2) * (tw + 10), (j // 2) * (th + 6)))
        sheet.save(f"{OUT}/chips_{k // per + 1:02d}.png")
    for nm, rs in (("label_sheet.csv", rows), ("label_key.csv", sorted(key, key=lambda x: x["id"]))):
        with open(f"{OUT}/{nm}", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rs[0].keys()), lineterminator="\n")
            w.writeheader(); w.writerows(rs)
    print(len(rows), "cells;", "before", pb, "after", pa)


if __name__ == "__main__":
    main()

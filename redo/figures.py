"""Before/after map series (R04, R05): one picture per period, every panel with its image date written under it.
Panels: Sentinel-2 before | Sentinel-2 after (+ cleared cells) / Sentinel-1 composite before | after (+ cleared cells).
Sentinel-2 is SWIR (red) over green (cyan) false colour: no true colour exists in the saved data.
Writes redo/results/clearing/maps/*.png and s2_pictures.csv. Deterministic. Run: python -I redo/figures.py"""
import csv
import json
import os
import sys
import numpy as np
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from PIL import Image, ImageDraw, ImageFont
from redo import rdio, s2pick, accuracy as A
from redo import measure as M

OUT = "redo/results/clearing/maps"
CROP = (95, 285, 130, 345)          # cols, rows shown (AOI with margin)
Z = 3
FONT = ImageFont.load_default(size=15)
SMALL = ImageFont.load_default(size=13)


def s1_gray(db):
    return np.dstack([np.clip((np.nan_to_num(db, nan=-25) + 25) / 25, 0, 1)] * 3)


def panel(rgb, crop, flag, lines_px, caption, sub, size_px):
    c0, c1, r0, r1 = crop
    a = rgb[r0:r1, c0:c1].copy() if rgb.shape[0] == A.H else rgb
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype("uint8")).resize(((c1 - c0) * Z, (r1 - r0) * Z), Image.NEAREST)
    if flag is not None:
        f = flag[r0:r1, c0:c1]
        ov = np.zeros((f.shape[0], f.shape[1], 4), "uint8")
        ov[f] = (255, 0, 200, 140)
        im = Image.alpha_composite(im.convert("RGBA"), Image.fromarray(ov).resize(im.size, Image.NEAREST)).convert("RGB")
    d = ImageDraw.Draw(im)
    for ln in lines_px:
        pts = [((x - c0 + 0.5) * Z, (y - r0 + 0.5) * Z) for x, y in ln]
        d.line(pts, fill=(255, 255, 0), width=2)
    out = Image.new("RGB", (im.width, im.height + 44), (255, 255, 255))
    out.paste(im, (0, 0))
    d = ImageDraw.Draw(out)
    d.text((4, im.height + 3), caption, fill=(0, 0, 0), font=FONT)
    d.text((4, im.height + 23), sub, fill=(60, 60, 60), font=SMALL)
    return out


def blank(w, h, text):
    im = Image.new("RGB", (w, h + 44), (235, 235, 235))
    ImageDraw.Draw(im).text((10, h // 2), text, fill=(0, 0, 0), font=FONT)
    return im


def line_pixels():
    out = []
    for ln in M.power_lines():
        out.append([((x - 541520) / 10, (720280 - y) / 10) for x, y in ln.coords])
    return out


def main():
    sel = json.load(open("redo/results/clearing/selection.json", encoding="utf-8"))
    R = M.compute(rdio.s1_scenes(), sel["drop_db"], sel["min_cells"])
    items = rdio.s2_items()
    box = (A.AOI[0], A.AOI[1], A.AOI[2], A.AOI[3])
    lines = line_pixels()
    os.makedirs(OUT, exist_ok=True)
    w, h = (CROP[1] - CROP[0]) * Z, (CROP[3] - CROP[2]) * Z
    crop = (CROP[0], CROP[1], CROP[2], CROP[3])
    base = R["base"]
    bl_txt = f"{base[0]['date']} to {base[-1]['date']}"
    pb = s2pick.pick(items, "2025-10-01", "2025-11-10", box)
    recs = []
    b_s2 = s2pick.false_colour(items[pb[0]]) if pb else None
    for gi, g in enumerate(R["groups"]):
        import datetime as dt
        pa = None
        for pad in (6, 20, 40):      # widen the window until the AOI is at least half clear; the real date is printed either way
            d0 = (dt.date.fromisoformat(g[0]["date"]) - dt.timedelta(days=pad)).isoformat()
            d1 = (dt.date.fromisoformat(g[-1]["date"]) + dt.timedelta(days=pad)).isoformat()
            pa = s2pick.pick(items, d0, d1, box)
            if pa and pa[2] >= 0.5:
                break
        flag = R["flags"][gi]
        a_s2 = s2pick.false_colour(items[pa[0]]) if pa else None
        tl = panel(b_s2, crop, None, lines, f"Sentinel-2 BEFORE  {pb[1]}", f"clear in AOI {100 * pb[2]:.0f}%  ({pb[0]})"[:60], 0) if pb else blank(w, h, "no clear S2 before")
        tr = panel(a_s2, crop, flag, lines, f"Sentinel-2 AFTER  {pa[1]}", f"clear in AOI {100 * pa[2]:.0f}%  magenta = flagged", 0) if pa else blank(w, h, f"no S2 item {d0} to {d1}")
        b1 = panel(s1_gray(R["b_db"]), crop, None, lines, f"Sentinel-1 BEFORE  {bl_txt}", "mean of 3 passes, VV dB", 0)
        a1 = panel(s1_gray(R["a_dbs"][gi]), crop, flag, lines, f"Sentinel-1 AFTER  {g[0]['date']} to {g[-1]['date']}",
                   f"mean of {len(g)} passes ({'+'.join(sorted({s['platform'] for s in g}))}); magenta = flagged", 0)
        W2 = tl.width * 2 + 10
        head = 54
        fig = Image.new("RGB", (W2, head + tl.height * 2 + 10), (255, 255, 255))
        d = ImageDraw.Draw(fig)
        d.text((6, 4), f"Period {gi + 1}: change from {bl_txt} to {g[0]['date']}..{g[-1]['date']}", fill=(0, 0, 0), font=FONT)
        d.text((6, 28), "Radar change consistent with loss of built-up signal; not proof of demolition. Yellow = OSM power line. Cells are 10 m; effective resolution about 30 m.",
               fill=(90, 0, 0), font=SMALL)
        fig.paste(tl, (0, head)); fig.paste(tr, (tl.width + 10, head))
        fig.paste(b1, (0, head + tl.height + 10)); fig.paste(a1, (tl.width + 10, head + tl.height + 10))
        fn = f"{OUT}/period_{gi + 1:02d}.png"
        fig.save(fn, optimize=False)
        recs.append({"period": gi + 1, "s1_before": bl_txt, "s1_after": f"{g[0]['date']}..{g[-1]['date']}",
                     "s2_before_item": pb[0] if pb else "", "s2_before_date": pb[1] if pb else "",
                     "s2_after_item": pa[0] if pa else "", "s2_after_date": pa[1] if pa else "",
                     "s2_after_clear_share_aoi": round(pa[2], 3) if pa else ""})
    with open("redo/results/clearing/s2_pictures.csv", "w", encoding="utf-8", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(recs[0].keys()), lineterminator="\n")
        wr.writeheader(); wr.writerows(recs)
    print(open("redo/results/clearing/s2_pictures.csv", encoding="utf-8").read())


if __name__ == "__main__":
    main()

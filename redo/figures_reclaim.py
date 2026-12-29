"""Before/after map series for the reclamation footprint (R04, R05): one picture per month, the date written under each panel.
Left: Sentinel-2 before (clearest usable baseline date). Right: Sentinel-2 in that month (clearest usable date in the month; if the month has
none, the newest earlier usable date, and the panel says so) with the cumulative footprint in magenta and the outline of session 1's final
radar-change cells in cyan. Plus map_final.png (footprint coloured by the month it first appeared). SWIR (red) over green (cyan) false colour,
fixed stretch. Writes redo/results/reclamation/maps/ and s2_pictures.csv. Run: python -I redo/figures_reclaim.py"""
import csv
import os
import sys
import numpy as np
from scipy import ndimage
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from PIL import Image, ImageDraw, ImageFont
from redo import reclaim2 as R, measure_reclaim as M, labels_reclaim as L

OUT = "redo/results/reclamation/maps"
CROP = R.AOI_R
Z = 3
FONT = ImageFont.load_default(size=15)
SMALL = ImageFont.load_default(size=13)


def panel(rgb, flag, s1, caption, sub, colours=None):
    c0, c1, r0, r1 = CROP
    a = rgb[r0:r1, c0:c1]
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype("uint8")).resize(((c1 - c0) * Z, (r1 - r0) * Z), Image.NEAREST).convert("RGBA")
    if flag is not None:
        f = flag[r0:r1, c0:c1]
        ov = np.zeros((f.shape[0], f.shape[1], 4), "uint8")
        ov[f] = (255, 0, 200, 150) if colours is None else colours[r0:r1, c0:c1][f]
        im = Image.alpha_composite(im, Image.fromarray(ov).resize(im.size, Image.NEAREST))
    if s1 is not None:
        up = np.kron(s1[r0:r1, c0:c1], np.ones((Z, Z), bool))
        edge = up & ~ndimage.binary_erosion(up)
        ov = np.zeros(edge.shape + (4,), "uint8")
        ov[edge] = (0, 255, 255, 255)
        im = Image.alpha_composite(im, Image.fromarray(ov))
    im = im.convert("RGB")
    out = Image.new("RGB", (im.width, im.height + 44), (255, 255, 255))
    out.paste(im, (0, 0))
    d = ImageDraw.Draw(out)
    d.text((4, im.height + 3), caption, fill=(0, 0, 0), font=FONT)
    d.text((4, im.height + 23), sub, fill=(60, 60, 60), font=SMALL)
    return out


def pick_for_month(Rn, mo):
    """(key, share, note): clearest usable date in the month, else the newest earlier usable date."""
    me = M.month_end_date(mo)
    p = L.clearest(Rn, mo + "-01", me)
    if p:
        return p[0], p[1], "in this month"
    earlier = [k for k in sorted(Rn["use"]) if k[0] <= me]
    k = earlier[-1]
    return k, Rn["q"][Rn["use"][k]["item"]][0], "NO usable date in this month: newest earlier usable date shown"


def main():
    Rn = M.compute()
    flag, _ = M.flagged_session1()
    os.makedirs(OUT, exist_ok=True)
    (kb, sb), _ = L.pictures(Rn)
    pb = L.fc(Rn["use"][kb])
    b0, b1 = R.FAMILIES["T"][0], R.FAMILIES["T"][1]
    recs = []
    first = np.full((R.H, R.W), -1, int)
    for i, mo in enumerate(Rn["months"]):
        first[(Rn["fp"][mo]) & (first < 0)] = i
        k, sh, note = pick_for_month(Rn, mo)
        pa = L.fc(Rn["use"][k])
        f = Rn["fp"][mo]
        aoir = R.box_mask(R.AOI_R)
        left = panel(pb, None, None, f"Sentinel-2 BEFORE  {kb[0]}", f"clearest usable date of the baseline {b0} to {b1}; AOI-R clear {100 * sb:.0f}%")
        right = panel(pa, f, flag, f"Sentinel-2  {k[0]}", f"{note}; AOI-R clear {100 * sh:.0f}%")
        W2 = left.width * 2 + 10
        head = 74
        fig = Image.new("RGB", (W2, head + left.height), (255, 255, 255))
        d = ImageDraw.Draw(fig)
        used = " ".join(Rn["used"][mo])
        d.text((6, 4), f"Footprint at the end of {mo} (cumulative against the baseline): {int((f & aoir).sum())} cells in AOI-R, about {M.ha_round(int((f & aoir).sum()))} ha", fill=(0, 0, 0), font=FONT)
        d.text((6, 26), f"Built from the last usable dates up to {M.month_end_date(mo)}: {used}", fill=(0, 0, 0), font=SMALL)
        d.text((6, 46), "Magenta = change consistent with land-like surface (not proof of reclamation). Cyan outline = session 1 radar change, final composite 2026-09-27 to 2026-11-02.",
               fill=(90, 0, 0), font=SMALL)
        fig.paste(left, (0, head)); fig.paste(right, (left.width + 10, head))
        fig.save(f"{OUT}/month_{mo}.png")
        recs.append({"month": mo, "s2_before_date": kb[0], "s2_before_item": kb[1], "s2_picture_date": k[0], "s2_picture_item": k[1],
                     "picture_in_month": int(note == "in this month"), "s2_picture_clear_share_aoi_r": f"{sh:.3f}", "footprint_dates_used": used})
    # final map coloured by first month
    pal = np.zeros((R.H, R.W, 4), "uint8")
    n = len(Rn["months"])
    for i in range(n):
        h = i / n
        # simple hue ramp from yellow to magenta, deterministic
        pal[first == i] = (255, int(255 * (1 - h)), int(255 * h), 190)
    kf, shf, _ = pick_for_month(Rn, Rn["months"][-1])
    pf = panel(L.fc(Rn["use"][kf]), first >= 0, flag, f"Sentinel-2  {kf[0]}", f"footprint coloured by the first month it appeared: Dec 2025 yellow to Nov 2026 magenta; cyan outline = session 1", colours=pal)
    pf.save(f"{OUT}/map_final.png")
    with open("redo/results/reclamation/s2_pictures.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(recs[0].keys()), lineterminator="\n")
        w.writeheader(); w.writerows(recs)
    print(open("redo/results/reclamation/s2_pictures.csv", encoding="utf-8").read())


if __name__ == "__main__":
    main()

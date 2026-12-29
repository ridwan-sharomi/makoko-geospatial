"""Input readers for the clearing measurement. No network, no clock, no randomness.
S1: every saved 427 x 501 x 3 raster (VV, VH, dataMask; linear gamma0) from mk_data/s1, s1_ext and s1_redo, by scene date.
S2: window bands rebuilt from saved byte ranges (mk/cog.py), same 10 m grid. Only files whose hash matches are used."""
import csv, glob, hashlib, json, os, re, sys
import numpy as np
sys.path.insert(0, ".")
from mk import cog  # noqa: E402

DATA = os.environ.get("MK_DATA_ROOT", "C:/makoko_distance/mk_data")
MAIN = "C:/makoko_distance"
WIN = (541520, 715270, 545790, 720280)         # EPSG:32631, 10 m: grid of all S1 files
W, H = 427, 501
MASKED_SCL = (0, 1, 3, 8, 9, 10)               # SCL classes treated as not clear (no data, defective, shadow, cloud, cirrus)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def _registers():
    """{absolute path: sha256} for every S1 file with a register row (main-checkout registers + this worktree's s1_redo)."""
    out = {}
    for r in csv.DictReader(open(f"{MAIN}/hashes/hashes_s1.csv", encoding="utf-8")):
        out[f"{DATA}/s1/{r['file']}"] = r["sha256"]
    for r in csv.DictReader(open(f"{MAIN}/hashes/hashes_s1_ext.csv", encoding="utf-8")):
        if r["kind"] == "tif":
            out[f"{MAIN}/{r['file']}"] = r["sha256"]
    if os.path.exists("hashes/hashes_s1_redo.csv"):
        for r in csv.DictReader(open("hashes/hashes_s1_redo.csv", encoding="utf-8")):
            if r["kind"] == "tif":
                out[r["file"]] = r["sha256"]
    return out


def s1_scenes(verify=True):
    """[{date 'YYYY-MM-DD', time, platform, path}] sorted by time. Files whose hash differs from the register are refused."""
    reg = _registers()
    out = []
    for p, want in sorted(reg.items()):
        m = re.search(r"(S1[AD])_(\d{8})T(\d{6})_", p)
        if not m or not os.path.exists(p):
            continue
        if verify and sha(p) != want:
            raise SystemExit(f"hash mismatch: {p}")
        d = m.group(2)
        out.append({"date": f"{d[:4]}-{d[4:6]}-{d[6:]}", "time": m.group(3), "platform": m.group(1), "path": p})
    out.sort(key=lambda s: (s["date"], s["time"]))
    return out


def read_s1(path):
    """(vv, vh, mask) float32 arrays, linear power; mask True where the data mask is 1."""
    import rasterio
    with rasterio.open(path) as s:
        a = s.read().astype("float32")
    return a[0], a[1], a[2] > 0


def to_db(x):
    with np.errstate(divide="ignore", invalid="ignore"):
        return 10 * np.log10(np.where(x > 0, x, np.nan))


# ---- Sentinel-2 ----
def s2_items():
    """{item id: {date, platform, cloud, files: {asset: {header, ranges{(s,e): path}}}}} from the S2 register."""
    rows = list(csv.DictReader(open(f"{MAIN}/hashes/hashes_s2.csv", encoding="utf-8")))
    items = {}
    for r in rows:
        if r["kind"] not in ("header", "tiles"):
            continue
        it = items.setdefault(r["item"], {"files": {}})
        d = it["files"].setdefault(r["asset"], {"header": None, "ranges": {}})
        p = f"{MAIN}/{r['file']}"
        if r["kind"] == "header":
            d["header"] = p
        else:
            s, e = (int(x) for x in r["byte_range"].split("-"))
            d["ranges"][(s, e)] = p
    out = {}
    for k, v in items.items():
        m = re.match(r"(S2[ABC])_T31NEH_(\d{8})T(\d{6})_L2A", k)
        if m:
            d = m.group(2)
            v.update(date=f"{d[:4]}-{d[4:6]}-{d[6:]}", platform=m.group(1))
            out[k] = v
    return out


def read_s2(item, asset):
    """Band on the 10 m window grid, uint16 (scaling not applied), or None if the asset is not saved."""
    d = item["files"].get(asset)
    if not d or not d["header"]:
        return None
    h = cog.parse_header(open(d["header"], "rb").read())
    if h["epsg"] != 32631:
        raise ValueError("S2 file is not EPSG:32631")
    p = cog.plan(h, WIN)
    try:
        blobs = {(s, e): open(d["ranges"][(s, e)], "rb").read() for s, e, _ in p["ranges"]}
    except KeyError:
        return None
    return cog.decode_window(h, p, cog.tile_bytes(h, p, blobs))

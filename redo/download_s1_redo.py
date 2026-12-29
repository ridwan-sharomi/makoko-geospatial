"""Download Sentinel-1A gamma0 passes (relative orbit 1) for the gap after the old window: 2026-03-25 to 2026-11-22
(S1A until 2026-06-28, then S1D on the same relative orbit; the platform is the file name prefix).

Adapted from mk/download_s1_ext.py and mk/download_s1.py (read and tested first; see redo/DECISIONS_REDO1.md).
Differences from the originals, on purpose:
- It does NOT import mk/config.py or mk/geometry.py (config holds quarantined thresholds). The request window is the
  grid of the existing rasters (read from the first saved s1 file), so the new files line up pixel for pixel.
- The catalogue point is the centre of that window, not the tower mean.
- The login is typed by the user in an interactive terminal; no login file is read. Nothing is stored or logged.
- Output goes to the new folder mk_data/s1_redo/ in the data root; hashes go to hashes/hashes_s1_redo.csv.
Acquisition choices kept from the originals and disclosed in the decisions file: GAMMA0_TERRAIN, COPERNICUS_30 DEM,
no speckle filter, IW, dual-pol VV+VH, ascending, relative orbit 1, 10 m, EPSG:32631.

Run from the worktree root:  python -I redo/download_s1_redo.py [--dry-run] [--first N] [--no-login-check]
--dry-run uses the public catalogue only (no login). Every request goes through mk/netlog.py (logs/outbound_requests.log).
"""
import csv
import datetime
import getpass
import hashlib
import json
import os
import sys
import time
import urllib.parse

sys.path.insert(0, ".")
import requests  # noqa: E402
from mk import netlog  # noqa: E402

DATA = os.environ.get("MK_DATA_ROOT", "C:/makoko_distance/mk_data")
OUT = DATA + "/s1_redo"
REF = DATA + "/s1/S1A_20251112T180200_gamma0T_VVVHmask_f32.tif"
HASHES = "hashes/hashes_s1_redo.csv"
START, END = "2026-03-25", "2026-11-22"
TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
PUBLIC_CLIENT = "cdse-public"
CAT_URL = "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"
PROC_URL = "https://sh.dataspace.copernicus.eu/api/v1/process"
FIELDS = ["file", "kind", "sha256", "bytes", "acquired_utc", "received_utc"]
SIZE = (427, 501, 3)
EVAL = """//VERSION=3
function setup(){return{input:[{bands:["VV","VH","dataMask"]}],
output:{bands:3,sampleType:"FLOAT32"}};}
function evaluatePixel(s){return[s.VV,s.VH,s.dataMask];}"""


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def window():
    """(x0, y0, x1, y1) in EPSG:32631 of the existing rasters, and the centre in lon/lat for the catalogue query."""
    import rasterio
    from pyproj import Transformer
    with rasterio.open(REF) as s:
        b = s.bounds
        assert s.crs.to_epsg() == 32631 and (s.width, s.height) == SIZE[:2]
    cx, cy = (b.left + b.right) / 2, (b.bottom + b.top) / 2
    lon, lat = Transformer.from_crs(32631, 4326, always_xy=True).transform(cx, cy)
    return (int(b.left), int(b.bottom), int(b.right), int(b.top)), (lon, lat)


def search(a, b, centre):
    lon, lat = centre
    flt = ("Collection/Name eq 'SENTINEL-1' and contains(Name,'IW_GRDH_1SDV') "
           f"and ContentDate/Start gt {a}T00:00:00.000Z and ContentDate/Start lt {b}T23:59:59.999Z "
           f"and OData.CSC.Intersects(area=geography'SRID=4326;POINT({lon:.5f} {lat:.5f})')")
    q = urllib.parse.urlencode({"$filter": flt, "$orderby": "ContentDate/Start asc", "$top": "100", "$expand": "Attributes"})
    r = netlog.request("GET", CAT_URL + "?" + q)
    r.raise_for_status()
    return r


class Auth:
    def __init__(self):
        try:
            self._pw = (input("CDSE user (e-mail): "), getpass.getpass("CDSE password: "))
        except (EOFError, OSError, KeyboardInterrupt):
            raise SystemExit("needs an interactive terminal: run this command yourself in a terminal")
        self._tok, self._exp = None, 0.0

    def token(self, force=False):
        if force or not self._tok or time.time() > self._exp - 90:
            r = netlog.request("POST", TOKEN_URL, data={"client_id": PUBLIC_CLIENT, "grant_type": "password",
                                                        "username": self._pw[0], "password": self._pw[1]})
            if r.status_code != 200:
                raise SystemExit(f"login refused by the token service: HTTP {r.status_code}")
            js = r.json()
            self._tok, self._exp = js["access_token"], time.time() + int(js.get("expires_in", 600))
        return self._tok


def fetch(tok, t, win):
    x0, y0, x1, y1 = win
    t0 = datetime.datetime.fromisoformat(t)
    lo = (t0 - datetime.timedelta(minutes=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    hi = (t0 + datetime.timedelta(minutes=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    body = {"input": {"bounds": {"bbox": [x0, y0, x1, y1], "properties": {"crs": "http://www.opengis.net/def/crs/EPSG/0/32631"}},
                      "data": [{"type": "sentinel-1-grd",
                                "dataFilter": {"timeRange": {"from": lo, "to": hi}, "acquisitionMode": "IW",
                                               "polarization": "DV", "orbitDirection": "ASCENDING"},
                                "processing": {"backCoeff": "GAMMA0_TERRAIN", "orthorectify": True,
                                               "demInstance": "COPERNICUS_30", "speckleFilter": {"type": "NONE"}}}]},
            "output": {"width": (x1 - x0) // 10, "height": (y1 - y0) // 10,
                       "responses": [{"identifier": "default", "format": {"type": "image/tiff"}}]},
            "evalscript": EVAL}
    r = netlog.request("POST", PROC_URL, json=body, headers={"Authorization": "Bearer " + tok}, timeout=300)
    r.raise_for_status()
    return r.content


def fetch_retry(auth, t, win):
    last = ""
    for wait in (0, 20, 60, 120, 240):
        if wait:
            time.sleep(wait)
        try:
            return fetch(auth.token(force=(last == "401")), t, win)
        except requests.HTTPError as e:
            code = e.response.status_code if e.response is not None else 0
            last = str(code)
            if code not in (401, 429, 500, 502, 503, 504):
                raise SystemExit(f"{t}: HTTP {code}")
        except requests.RequestException as e:
            last = type(e).__name__
    raise SystemExit(f"{t}: failed after retries ({last})")


def check_tiff(data):
    import rasterio
    from rasterio.io import MemoryFile
    with MemoryFile(data) as mf, mf.open() as s:
        ok = (s.width, s.height, s.count) == SIZE and s.dtypes[0] == "float32" and s.crs.to_epsg() == 32631
        share = float((s.read(3) > 0).mean()) if ok else 0.0
    return ok, share


class Saver:
    def __init__(self):
        os.makedirs(OUT, exist_ok=True)
        os.makedirs("hashes", exist_ok=True)
        self.rows = list(csv.DictReader(open(HASHES, encoding="utf-8"))) if os.path.exists(HASHES) else []
        self.have = {r["file"]: r for r in self.rows}

    def verified(self, path):
        r = self.have.get(path)
        return bool(r) and os.path.exists(path) and sha(open(path, "rb").read()) == r["sha256"]

    def save(self, path, data, kind, acquired=""):
        if path in self.have and os.path.exists(path):
            raise SystemExit(f"{path} exists and does not match its recorded hash; not overwriting")
        open(path, "wb").write(data)
        row = {"file": path, "kind": kind, "sha256": sha(data), "bytes": len(data), "acquired_utc": acquired, "received_utc": now()}
        self.rows.append(row)
        self.have[path] = row
        self.write()

    def write(self):
        with open(HASHES, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
            w.writeheader()
            w.writerows(sorted(self.rows, key=lambda r: r["file"]))


def main():
    dry = "--dry-run" in sys.argv
    first = int(sys.argv[sys.argv.index("--first") + 1]) if "--first" in sys.argv else None
    win, centre = window()
    print("window", win, "centre lon/lat", f"{centre[0]:.5f} {centre[1]:.5f}")
    S = Saver()
    # monthly chunks: all platforms and orbits return more than 100 products for the whole period
    rows = []
    d = datetime.date.fromisoformat(START)
    end = datetime.date.fromisoformat(END)
    i = 0
    while d <= end:
        nxt = datetime.date(d.year + (d.month == 12), d.month % 12 + 1, 1)
        b = min(nxt - datetime.timedelta(days=1), end)
        i += 1
        path = f"{OUT}/catalogue_all_{i:02d}.json"
        if S.verified(path):
            js = json.load(open(path, encoding="utf-8"))
        else:
            r = search(d.isoformat(), b.isoformat(), centre)
            js = r.json()
            S.save(path, r.content, "catalogue")
        if len(js["value"]) >= 100:
            raise SystemExit("catalogue limit may have cut the list")
        for p in js["value"]:
            a = {x["Name"]: x["Value"] for x in p.get("Attributes", [])}
            rows.append((p["ContentDate"]["Start"][:19], str(a.get("relativeOrbitNumber")), p["Name"][:3], a.get("orbitDirection")))
        d = nxt
    # S1A ends on 2026-06-28 over this site; S1D flies the same relative orbit afterwards. S1A and S1D both kept (decision D4).
    plat = {t: pl for t, o, pl, d in rows if o == "1" and d == "ASCENDING" and pl in ("S1A", "S1D")}
    todo = sorted(plat)
    print(len(rows), "products;", len(todo), "passes of relative orbit 1:", todo[:1], "to", todo[-1:],
          {k: list(plat.values()).count(k) for k in ("S1A", "S1D")})
    gaps = [(x, y) for x, y in zip(todo, todo[1:]) if (datetime.datetime.fromisoformat(y) - datetime.datetime.fromisoformat(x)).days > 24]
    print("gaps longer than 24 days:", gaps or "none")
    if dry:
        return
    auth = Auth()
    auth.token()
    print("login accepted")
    n = 0
    for t in todo:
        fn = f"{OUT}/{plat[t]}_{t.replace('-', '').replace(':', '')}_gamma0T_VVVHmask_f32.tif"
        if S.verified(fn):
            continue
        if first is not None and n >= first:
            break
        data = fetch_retry(auth, t, win)
        ok, share = check_tiff(data)
        if not ok:
            raise SystemExit(f"{t}: the response is not a 427 x 501 x 3 float32 EPSG:32631 image")
        S.save(fn, data, "tif", acquired=t)
        n += 1
        print(f"{t} saved, {len(data)} bytes, {100 * share:.0f}% of the window has data")
        time.sleep(0.3)
    print("saved this run:", n, "| rows in the hash list:", len(S.rows))


if __name__ == "__main__":
    main()

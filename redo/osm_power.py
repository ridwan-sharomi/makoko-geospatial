"""Fresh Overpass query for power lines, towers and poles in and around the S1 window (R07 source: OpenStreetMap).
Saves the raw response under the data root (mk_data/osm_redo/) and its SHA-256 in hashes/hashes_osm_redo.csv.
Every request goes through mk/netlog.py. Run: python -I redo/osm_power.py"""
import csv, hashlib, os, sys, datetime
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from pyproj import Transformer
from mk import netlog

DATA = "C:/makoko_distance/mk_data/osm_redo"
BOX = (541520 - 1500, 715270 - 1500, 545790 + 1500, 720280 + 1500)   # window plus 1.5 km, EPSG:32631
tr = Transformer.from_crs(32631, 4326, always_xy=True)
lo = tr.transform(BOX[0], BOX[1]); hi = tr.transform(BOX[2], BOX[3])
s, w, n, e = round(lo[1], 5), round(lo[0], 5), round(hi[1], 5), round(hi[0], 5)
Q = f"""[out:json][timeout:90];
(way["power"~"^(line|minor_line|cable)$"]({s},{w},{n},{e});
 node["power"~"^(tower|pole|portal)$"]({s},{w},{n},{e}););
out body geom;"""
r = netlog.request("POST", "https://overpass-api.de/api/interpreter", data={"data": Q}, timeout=120,
                   headers={"User-Agent": "research-script/1.0"})
print("HTTP", r.status_code, len(r.content))
r.raise_for_status()
os.makedirs(DATA, exist_ok=True)
fn = f"{DATA}/overpass_power.json"
open(fn, "wb").write(r.content)
open(f"{DATA}/overpass_query.txt", "w", encoding="utf-8").write(Q)
h = hashlib.sha256(r.content).hexdigest()
with open("hashes/hashes_osm_redo.csv", "w", newline="", encoding="utf-8") as f:
    wr = csv.writer(f, lineterminator="\n"); wr.writerow(["file", "sha256", "bytes", "received_utc"])
    wr.writerow([fn, h, len(r.content), datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")])
import json
js = json.loads(r.content)
print(js.get("osm3s", {}).get("timestamp_osm_base"), len(js["elements"]))
from collections import Counter
print(Counter((x["type"], x.get("tags", {}).get("power")) for x in js["elements"]))

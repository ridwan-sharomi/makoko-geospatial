"""Fresh Overpass query: features named Makoko (and their geometry) near the S1 window. Saves raw response + hash.
Run: python -I redo/osm_makoko.py"""
import csv, hashlib, os, sys, datetime, json
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from mk import netlog
DATA = "C:/makoko_distance/mk_data/osm_redo"
Q = '[out:json][timeout:90];(nwr["name"~"Makoko",i](6.44,3.34,6.56,3.44););out body geom;'
r = netlog.request("POST", "https://overpass-api.de/api/interpreter", data={"data": Q}, timeout=120, headers={"User-Agent": "research-script/1.0"})
print("HTTP", r.status_code, len(r.content)); r.raise_for_status()
os.makedirs(DATA, exist_ok=True)
fn = f"{DATA}/overpass_makoko.json"; open(fn, "wb").write(r.content)
open(f"{DATA}/overpass_makoko_query.txt", "w", encoding="utf-8").write(Q)
rows = list(csv.reader(open("hashes/hashes_osm_redo.csv", encoding="utf-8")))
rows = [x for x in rows if x[0] != fn] + [[fn, hashlib.sha256(r.content).hexdigest(), len(r.content), datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")]]
rows = [rows[0]] + sorted(rows[1:])
with open("hashes/hashes_osm_redo.csv", "w", newline="", encoding="utf-8") as f: csv.writer(f, lineterminator="\n").writerows(rows)
for e in json.loads(r.content)["elements"]:
    print(e["type"], e["id"], {k: v for k, v in e.get("tags", {}).items() if k in ("name", "place", "landuse", "natural", "building", "boundary")}, "pts", len(e.get("geometry", [])) or "-")

# Where the data of the clearing session lives (mk_data/ is git-ignored)

All data stays in the main checkout `C:/makoko_distance` and is read by absolute path (RULESET_v2 section 4).
A reader can rebuild the inputs by obtaining the same files and checking SHA-256 against the registers committed here.

| Data | Location | Register (committed) |
|---|---|---|
| S1 2025-11-12 to 2026-03-24 (12) | `C:/makoko_distance/mk_data/s1/` | `hashes/hashes_s1.csv` |
| S1 2020-12-08 to 2025-10-31 (146 + catalogue json) | `C:/makoko_distance/mk_data/s1_ext/` | `hashes/hashes_s1_ext.csv` |
| S1 2026-04-05 to 2026-11-02 (new, this session) | `C:/makoko_distance/mk_data/s1_redo/` | `hashes/hashes_s1_redo.csv` |
| S2 byte ranges | `C:/makoko_distance/mk_data/s2/raw/` | `hashes/hashes_s2.csv` |
| OSM Overpass responses (new) | `C:/makoko_distance/mk_data/osm_redo/` | `hashes/hashes_osm_redo.csv` |
| Every outbound request | `logs/outbound_requests.log` (this branch) | |

Re-check: `python -I redo/reuse_check.py` (old files) and `python -I redo/rdio.py`-based loaders refuse any S1 file whose
hash differs from its register row.

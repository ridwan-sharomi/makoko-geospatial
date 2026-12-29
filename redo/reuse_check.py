"""Re-hash every reusable raw file against its register row (hashes/*.csv).

Writes redo/results/reuse_manifest.csv with columns: file, register, match.
match is one of: match, mismatch, missing (file absent on disk), no_hash (register row has
no sha256, e.g. a failed download). Output is sorted and has no timestamps.

Usage: python -I redo/reuse_check.py [DATA_ROOT]
DATA_ROOT defaults to C:/makoko_distance (the main checkout that holds the git-ignored data).
Reads only data folders and register CSVs; changes nothing outside redo/results/.
"""
import csv
import hashlib
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else "C:/makoko_distance")
OUT = Path(__file__).resolve().parent / "results" / "reuse_manifest.csv"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rows(register: str):
    if not (ROOT / "hashes" / register).exists():  # registers not in this repository (legal, OSINT) are skipped
        return
    with open(ROOT / "hashes" / register, encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


def entries():
    # (display path relative to ROOT, register name, expected sha or "")
    for r in rows("hashes_s1.csv"):
        yield f"mk_data/s1/{r['file']}", "hashes_s1.csv", r["sha256"]
    for r in rows("hashes_s1_ext.csv"):
        yield r["file"], "hashes_s1_ext.csv", r["sha256"]
    for r in rows("hashes_s2.csv"):
        yield r["file"], "hashes_s2.csv", r["sha256"]
    for r in rows("hashes_legal.csv"):
        yield f"lg_data/raw/{r['file']}", "hashes_legal.csv", r["sha256"]
    for r in rows("hashes_osint.csv"):
        yield f"osint_sources/{r['file']}", "hashes_osint.csv", r["sha256"]
    for r in rows("hashes_web.csv"):
        # register has an id and a hash of the saved html; failed rows have no hash
        yield f"mk_data/web/{r['id']}.html", "hashes_web.csv", r["sha256"]


def main():
    out = []
    for rel, reg, want in entries():
        p = ROOT / rel
        if not want:
            m = "no_hash"
        elif not p.is_file():
            m = "missing"
        else:
            m = "match" if sha256(p) == want else "mismatch"
        out.append((rel, reg, m))
    out.sort()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["file", "register", "match"])
        w.writerows(out)
    from collections import Counter
    c = Counter((reg, m) for _, reg, m in out)
    for k in sorted(c):
        print(k[0], k[1], c[k])
    bad = [(f, r, m) for f, r, m in out if m in ("mismatch", "missing")]
    for b in bad:
        print("NOT REUSABLE:", *b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

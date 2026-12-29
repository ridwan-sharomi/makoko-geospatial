"""Compare the footprint flags with my labels (opened only after labelling; redo/labels_claude_reclaim.csv was written blind to label_key.csv).
When the user's sheet is back (label_sheet.csv, column label_user) agreement and Cohen's kappa are computed too (R10, R11).
Writes redo/results/reclamation/label_stats.json. Run: python -I redo/label_stats_reclaim.py"""
import csv
import json
import math
import sys
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
D = "redo/results/reclamation/labels"
OUT = "redo/results/reclamation"


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 3), round(c + h, 3)]


def kappa(a, b, ids):
    cats = sorted(set(a[i] for i in ids) | set(b[i] for i in ids))
    n = len(ids)
    po = sum(1 for i in ids if a[i] == b[i]) / n
    pe = sum((sum(1 for i in ids if a[i] == c) / n) * (sum(1 for i in ids if b[i] == c) / n) for c in cats)
    return round((po - pe) / (1 - pe), 3) if pe < 1 else None


def main():
    key = {r["id"]: r["group"] for r in csv.DictReader(open(f"{D}/label_key.csv", encoding="utf-8"))}
    lab = {r["id"]: r["label"].strip().upper() for r in csv.DictReader(open("redo/labels_claude_reclaim.csv", encoding="utf-8"))}
    assert set(key) == set(lab)
    out = {"labeller": "Claude (single labeller, blind to group, S2 SWIR/green false colour, fixed stretch)",
           "question": "what does the centre of the right (after) chip look like: L land, bare ground, fill or structures; W water; U unclear"}
    for g in ("session1_flagged", "baseline_open_water"):
        ids = [i for i in key if key[i] == g]
        c = {k: sum(1 for i in ids if lab[i] == k) for k in "LWU"}
        k, n = c["W"], c["W"] + c["L"]
        out[g] = dict(c, n=len(ids), water_share_excluding_unclear=round(k / max(n, 1), 3), wilson95_water=wilson(k, n))
    user = {}
    try:
        user = {r["id"]: r["label_user"].strip().upper() for r in csv.DictReader(open(f"{D}/label_sheet.csv", encoding="utf-8")) if r["label_user"].strip()}
    except FileNotFoundError:
        pass
    if user:
        ids = sorted(i for i in user if i in lab)
        ag = sum(1 for i in ids if user[i] == lab[i])
        out["user_agreement"] = {"n": len(ids), "agree": ag, "share": round(ag / max(len(ids), 1), 3), "cohen_kappa": kappa(lab, user, ids),
                                 "user_counts": {k: sum(1 for i in ids if user[i] == k) for k in "LWU"}}
    else:
        out["user_agreement"] = "user sheet not yet returned"
    json.dump(out, open(f"{OUT}/label_stats.json", "w", encoding="utf-8", newline="\n"), indent=1, sort_keys=True)
    print(json.dumps(out, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()

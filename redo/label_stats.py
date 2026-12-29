"""Compare the radar flags with my labels (opened only after labelling; labels_claude.csv was written blind to label_key.csv).
When the user's sheet is back (label_sheet.csv, column label_user), agreement is computed too. Writes label_stats.json.
Run: python -I redo/label_stats.py"""
import csv, json, math, sys
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
D = "redo/results/clearing/labels"


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 3), round(c + h, 3)]


def main():
    key = {r["id"]: int(r["flagged_by_radar"]) for r in csv.DictReader(open(f"{D}/label_key.csv", encoding="utf-8"))}
    lab = {r["id"]: r["label"] for r in csv.DictReader(open("redo/labels_claude.csv", encoding="utf-8"))}
    assert set(key) == set(lab)
    summ = json.load(open("redo/results/clearing/summary.json", encoding="utf-8"))
    n_f = summ["final"]["cells_aoi"]
    n_u = summ["built_cells_aoi_before"] - n_f
    out = {"labeller": "Claude (single labeller, blind to flag status, S2 10 m SWIR/green false colour)"}
    for tag, f in (("flagged", 1), ("not_flagged", 0)):
        ids = [i for i in key if key[i] == f]
        c = {k: sum(1 for i in ids if lab[i] == k) for k in "GSU"}
        out[tag] = dict(c, n=len(ids))
    fl, un = out["flagged"], out["not_flagged"]
    k, n = fl["G"], fl["G"] + fl["S"]
    out["precision_excluding_unclear"] = {"G_of_G_plus_S": [k, n], "share": round(k / max(n, 1), 3), "wilson95": wilson(k, n)}
    out["precision_unclear_as_wrong"] = {"share": round(fl["G"] / fl["n"], 3), "wilson95": wilson(fl["G"], fl["n"])}
    out["precision_unclear_as_right"] = {"share": round((fl["G"] + fl["U"]) / fl["n"], 3)}
    k2, n2 = un["G"], un["G"] + un["S"]
    out["unflagged_labelled_G_share"] = {"share": round(k2 / max(n2, 1), 3), "wilson95": wilson(k2, n2), "k_n": [k2, n2]}
    # population-weighted estimate of recall among built-up AOI cells (unclear excluded), with the two populations as sampled
    est_found = n_f * out["precision_excluding_unclear"]["share"]
    est_missed = n_u * out["unflagged_labelled_G_share"]["share"]
    out["population_weighted"] = {"flagged_cells_aoi": n_f, "unflagged_built_cells_aoi": n_u,
                                  "est_true_clearing_found": round(est_found), "est_true_clearing_missed": round(est_missed),
                                  "est_recall": round(est_found / max(est_found + est_missed, 1), 3),
                                  "note": "small samples, my labels only; S2 at 10 m with haze is a weak reference"}
    try:
        user = {r["id"]: r["label_user"].strip().upper() for r in csv.DictReader(open(f"{D}/label_sheet.csv", encoding="utf-8")) if r["label_user"].strip()}
    except FileNotFoundError:
        user = {}
    if user:
        both = [i for i in user if i in lab]
        agree = sum(1 for i in both if user[i] == lab[i])
        out["user_agreement"] = {"n": len(both), "agree": agree, "share": round(agree / max(len(both), 1), 3)}
    else:
        out["user_agreement"] = "user sheet not yet returned"
    json.dump(out, open("redo/results/clearing/label_stats.json", "w", encoding="utf-8", newline="\n"), indent=1, sort_keys=True)
    print(json.dumps(out, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()

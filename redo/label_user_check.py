"""User's hand check (U29, R10, R11): agreement between the user's labels and mine, by radar flag. Addendum: does not change
the frozen result files. Writes redo/results/clearing/labels/user_check.json. Run: python -I redo/label_user_check.py"""
import csv, json, sys
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
D = "redo/results/clearing/labels"
key = {r["id"]: int(r["flagged_by_radar"]) for r in csv.DictReader(open(f"{D}/label_key.csv", encoding="utf-8"))}
me = {r["id"]: r["label"] for r in csv.DictReader(open("redo/labels_claude.csv", encoding="utf-8"))}
us = {r["id"]: r["label_user"].strip().upper() for r in csv.DictReader(open(f"{D}/label_sheet.csv", encoding="utf-8"))}
out = {"n": len(us), "user_label_counts": {k: sum(1 for v in us.values() if v == k) for k in sorted(set(us.values()))}}
out["agree_all"] = sum(1 for i in us if us[i] == me[i])
out["agree_share"] = round(out["agree_all"] / len(us), 3)
for tag, f in (("flagged", 1), ("not_flagged", 0)):
    ids = [i for i in us if key[i] == f]
    c = {k: sum(1 for i in ids if us[i] == k) for k in "GSU"}
    out[f"user_{tag}"] = dict(c, n=len(ids))
    out[f"agree_{tag}"] = sum(1 for i in ids if us[i] == me[i])
k = sorted(set(us.values()) | set(me.values()))
out["confusion_me_rows_user_cols"] = {a: {b: sum(1 for i in us if me[i] == a and us[i] == b) for b in k} for a in k}
po = out["agree_share"]
pe = sum((sum(1 for i in us if me[i] == c) / len(us)) * (sum(1 for i in us if us[i] == c) / len(us)) for c in k)
out["cohen_kappa"] = round((po - pe) / (1 - pe), 3) if pe < 1 else None
fl = out["user_flagged"]
out["user_precision_G_of_G_plus_S_flagged"] = round(fl["G"] / max(fl["G"] + fl["S"], 1), 3)
json.dump(out, open(f"{D}/user_check.json", "w", encoding="utf-8", newline="\n"), indent=1, sort_keys=True)
print(json.dumps(out, indent=1, sort_keys=True))

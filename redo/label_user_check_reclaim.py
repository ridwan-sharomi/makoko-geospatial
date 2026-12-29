"""User's hand check (U29, R10, R11): agreement between the user's labels and mine, by group. Addendum: does not change the frozen result
files. Writes redo/results/reclamation/labels/user_check.json. Run: python -I redo/label_user_check_reclaim.py"""
import csv
import json
import sys
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
D = "redo/results/reclamation/labels"
key = {r["id"]: r["group"] for r in csv.DictReader(open(f"{D}/label_key.csv", encoding="utf-8"))}
me = {r["id"]: r["label"].strip().upper() for r in csv.DictReader(open("redo/labels_claude_reclaim.csv", encoding="utf-8"))}
us = {r["id"]: r["label_user"].strip().upper() for r in csv.DictReader(open(f"{D}/label_sheet.csv", encoding="utf-8"))}
ids = sorted(us)
out = {"n": len(ids), "user_label_counts": {k: sum(1 for v in us.values() if v == k) for k in sorted(set(us.values()))}}
out["agree_all"] = sum(1 for i in ids if us[i] == me[i])
out["agree_share"] = round(out["agree_all"] / len(ids), 3)
cats = sorted(set(us.values()) | set(me.values()))
for g in ("session1_flagged", "baseline_open_water"):
    gi = [i for i in ids if key[i] == g]
    out[g] = {"n": len(gi), "user": {k: sum(1 for i in gi if us[i] == k) for k in "LWU"}, "me": {k: sum(1 for i in gi if me[i] == k) for k in "LWU"},
              "agree": sum(1 for i in gi if us[i] == me[i])}
out["confusion_me_rows_user_cols"] = {a: {b: sum(1 for i in ids if me[i] == a and us[i] == b) for b in cats} for a in cats}
po = out["agree_share"]
pe = sum((sum(1 for i in ids if me[i] == c) / len(ids)) * (sum(1 for i in ids if us[i] == c) / len(ids)) for c in cats)
out["cohen_kappa"] = round((po - pe) / (1 - pe), 3) if pe < 1 else None
json.dump(out, open(f"{D}/user_check.json", "w", encoding="utf-8", newline="\n"), indent=1, sort_keys=True)
print(json.dumps(out, indent=1, sort_keys=True))

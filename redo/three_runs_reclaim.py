"""Three identical runs: run redo/run_all_reclaim.py three times and compare the SHA-256 of every file in redo/results/reclamation.
Writes redo/results/reclamation/three_runs.txt (hashes of the third run, and the verdict). Run: python -I redo/three_runs_reclaim.py"""
import hashlib, os, subprocess, sys
D = "redo/results/reclamation"
SKIP = {"three_runs.txt"}


def snap():
    out = {}
    for root, _, files in os.walk(D):
        for f in sorted(files):
            p = os.path.join(root, f).replace("\\", "/")
            if f in SKIP:
                continue
            out[p] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return out


runs = []
for i in range(3):
    r = subprocess.run([sys.executable, "-I", "redo/run_all_reclaim.py"], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-2000:]); sys.exit(1)
    runs.append(snap())
same = runs[0] == runs[1] == runs[2]
diff = sorted(k for k in set(runs[0]) | set(runs[1]) | set(runs[2]) if not (runs[0].get(k) == runs[1].get(k) == runs[2].get(k)))
with open(f"{D}/three_runs.txt", "w", encoding="utf-8", newline="\n") as f:
    f.write(f"three runs identical: {same}\nfiles compared: {len(runs[2])}\n")
    for d in diff:
        f.write(f"DIFFERS: {d}\n")
    for k in sorted(runs[2]):
        f.write(f"{runs[2][k]}  {k}\n")
print("identical:", same, "files:", len(runs[2]), "differ:", diff)
sys.exit(0 if same else 1)

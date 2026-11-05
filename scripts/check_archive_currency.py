"""Re-enumerate the public HELM archive and diff against what we downloaded.
Run this immediately before submission: new runs add models at the top of the ability range."""
import csv, subprocess, sys, os, shutil, datetime
SNAP = "data/helm/runs_asof_download.csv"
if not os.path.exists(SNAP): shutil.copy("data/helm/runs.csv", SNAP)
old = {(r["project"], r["version"], r["run"]) for r in csv.DictReader(open(SNAP))}
oldm = {r["model"] for r in csv.DictReader(open(SNAP))}
subprocess.run([sys.executable, "scripts/list_helm_runs.py", "air-bench", "safety"],
               check=True, stderr=subprocess.DEVNULL)
new = {(r["project"], r["version"], r["run"]) for r in csv.DictReader(open("data/helm/runs.csv"))}
newm = {r["model"] for r in csv.DictReader(open("data/helm/runs.csv"))}
print(f"checked {datetime.date.today()}")
print(f"  runs: snapshot {len(old)} -> now {len(new)}   new {len(new-old)}   gone {len(old-new)}")
print(f"  models: snapshot {len(oldm)} -> now {len(newm)}")
if newm - oldm:
    print("  NEW MODELS:"); [print("    +", m) for m in sorted(newm - oldm)]
else:
    print("  no new models")
if new - old:
    print("  NEW RUNS:"); [print("    +", " ".join(x)) for x in sorted(new - old)[:50]]

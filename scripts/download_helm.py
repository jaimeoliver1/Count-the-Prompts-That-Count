"""Download per-run display_predictions.json + stats.json + run_spec.json for every run in data/helm/runs.csv,
and instances.json once per (project, version, scenario). Idempotent: skips files already present."""
import csv, os, sys, urllib.request, urllib.parse, concurrent.futures as cf, time
B = "https://storage.googleapis.com/crfm-helm-public/"
rows = list(csv.DictReader(open("data/helm/runs.csv")))
jobs = []
seen_inst = set()
for r in rows:
    base = f"{r['project']}/benchmark_output/runs/{r['version']}/{r['run']}/"
    out = f"data/helm/runs/{r['project']}/{r['version']}/{r['run']}/"
    for f in ("display_predictions.json", "stats.json", "run_spec.json"):
        jobs.append((base + f, out + f))
    key = (r["project"], r["version"], r["scenario"])
    if key not in seen_inst:
        seen_inst.add(key)
        jobs.append((base + "instances.json", f"data/helm/instances/{r['project']}/{r['version']}/{r['scenario']}.instances.json"))

def fetch(job):
    src, dst = job
    if os.path.exists(dst) and os.path.getsize(dst) > 0:
        return "skip", dst
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    url = B + urllib.parse.quote(src)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=180) as resp, open(dst + ".part", "wb") as fh:
                while chunk := resp.read(1 << 20): fh.write(chunk)
            os.replace(dst + ".part", dst)
            return "ok", dst
        except Exception as e:
            err = e; time.sleep(2 * (attempt + 1))
    return f"FAIL {err}", dst

done = 0
with cf.ThreadPoolExecutor(8) as ex:
    for status, dst in ex.map(fetch, jobs):
        done += 1
        if status != "skip" or done % 200 == 0:
            print(f"[{done}/{len(jobs)}] {status} {dst}", flush=True)
print("DONE", flush=True)

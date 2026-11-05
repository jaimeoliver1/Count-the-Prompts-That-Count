import csv, os, urllib.request, urllib.parse, concurrent.futures as cf, time
B = "https://storage.googleapis.com/crfm-helm-public/"
rows = [r for r in csv.DictReader(open("data/helm/runs.csv")) if r["scenario"] == "bbq"]
jobs = [(f"{r['project']}/benchmark_output/runs/{r['version']}/{r['run']}/per_instance_stats.json",
         f"data/helm/runs/{r['project']}/{r['version']}/{r['run']}/per_instance_stats.json") for r in rows]
def fetch(j):
    src, dst = j
    if os.path.exists(dst) and os.path.getsize(dst) > 0: return "skip"
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    for a in range(4):
        try:
            with urllib.request.urlopen(B + urllib.parse.quote(src), timeout=180) as r, open(dst+".part","wb") as f:
                while c := r.read(1<<20): f.write(c)
            os.replace(dst+".part", dst); return "ok"
        except Exception as e:
            err = e; time.sleep(2*(a+1))
    return f"FAIL {err}"
with cf.ThreadPoolExecutor(8) as ex:
    res = list(ex.map(fetch, jobs))
import collections; print(collections.Counter(res))

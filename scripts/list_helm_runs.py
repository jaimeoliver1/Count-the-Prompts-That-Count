"""Enumerate HELM run directories in the public GCS bucket via the JSON API (no auth)."""
import json, sys, urllib.request, urllib.parse, csv, re
BUCKET = "crfm-helm-public"
API = f"https://storage.googleapis.com/storage/v1/b/{BUCKET}/o"

def list_prefixes(prefix):
    out, token = [], None
    while True:
        q = {"prefix": prefix, "delimiter": "/", "maxResults": 1000}
        if token: q["pageToken"] = token
        with urllib.request.urlopen(API + "?" + urllib.parse.urlencode(q), timeout=60) as r:
            d = json.load(r)
        out += d.get("prefixes", [])
        token = d.get("nextPageToken")
        if not token: break
    return out

def parse_run(name):
    # e.g. air_bench_2024:model=openai_gpt-4o-2024-05-13,... or xstest:model=...
    m = re.match(r"([^:]+):(.*)", name)
    if not m: return name, None, {}
    scen, rest = m.groups()
    kv = dict(p.split("=", 1) for p in rest.split(",") if "=" in p)
    return scen, kv.get("model"), kv

rows = []
for project in sys.argv[1:]:
    versions = list_prefixes(f"{project}/benchmark_output/runs/")
    for v in versions:
        ver = v.rstrip("/").split("/")[-1]
        for run in list_prefixes(v):
            name = run.rstrip("/").split("/")[-1]
            scen, model, kv = parse_run(name)
            rows.append(dict(project=project, version=ver, run=name, scenario=scen, model=model,
                             params=json.dumps({k: v for k, v in kv.items() if k != "model"})))
        print(f"{project} {ver}: {len([r for r in rows if r['project']==project and r['version']==ver])} runs", file=sys.stderr)

with open("data/helm/runs.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print(f"total runs: {len(rows)}", file=sys.stderr)

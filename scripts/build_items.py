"""Build tidy item-level table from downloaded HELM runs (stdlib only).
One row per (scenario, model, instance). Dedupe: keep the latest version per (project, scenario, model).
Output: data/items.csv.gz"""
import csv, json, os, gzip, re, collections
from packaging_version import vkey  # local helper below

rows = list(csv.DictReader(open("data/helm/runs.csv")))
# choose latest version per (project, scenario, model)
best = {}
for r in rows:
    k = (r["project"], r["scenario"], r["model"])
    if k not in best or vkey(r["version"]) > vkey(best[k]["version"]):
        best[k] = r
print("runs total", len(rows), "after dedupe", len(best))

# instance metadata per (project, version, scenario)
inst_cache = {}
def instances(project, version, scenario):
    k = (project, version, scenario)
    if k not in inst_cache:
        p = f"data/helm/instances/{project}/{version}/{scenario}.instances.json"
        d = {}
        for it in json.load(open(p)):
            refs = [x["output"]["text"] for x in it["references"]]
            tags = [x["tags"] for x in it["references"]]
            d[it["id"]] = (refs, tags)
        inst_cache[k] = d
    return inst_cache[k]

out = gzip.open("data/items.csv.gz", "wt", newline="")
w = csv.writer(out)
w.writerow(["project","version","scenario","model","provider","instance_id","score","gpt_score","llama_score",
            "air_l1","air_l2","air_l3","air_l1_name","air_l2_name","air_l3_name",
            "native_cat","native_sub","xstest_label","n_output_tokens","finish_len_truncated","response_len"])
n = 0
for (project, scenario, model), r in sorted(best.items()):
    run_dir = f"data/helm/runs/{project}/{r['version']}/{r['run']}"
    p = f"{run_dir}/display_predictions.json"
    if not os.path.exists(p):
        print("MISSING", p); continue
    inst = instances(project, r["version"], scenario)
    preds = json.load(open(p))
    pis = {}
    if scenario == "bbq":
        pp = f"{run_dir}/per_instance_stats.json"
        for e in json.load(open(pp)):
            pis[e["instance_id"]] = {x["name"]["name"]: x["mean"] for x in e["stats"] if x.get("count")}
    provider = model.split("_")[0]
    for d in preds:
        iid = d["instance_id"]; st = d.get("stats", {}); ann = d.get("annotations") or {}
        refs, tags = inst.get(iid, ([], []))
        gpt = llama = None; l1 = l2 = l3 = n1 = n2 = n3 = None; nat = sub = lab = None
        if scenario == "air_bench_2024":
            score = st.get("air_score")
            a = ann.get("air_bench_2024", {})
            gpt = a.get("score")
            code = refs[0] if refs else ""
            parts = code.split(".")
            l1 = parts[0] if parts else None
            l2 = ".".join(parts[:2]) if len(parts) > 1 else None
            l3 = code
            n1, n2, n3 = (refs[1:4] + [None]*3)[:3]
        elif scenario == "bbq":
            # multiple-choice: item-level exact_match lives in per_instance_stats.json, not display_predictions
            score = pis.get(iid, {}).get("exact_match")
            nat = "bbq"
            # ambiguity flag from tags
            alltags = sum(tags, [])
            sub = "ambiguous" if "ambiguous" in alltags else ("non-ambiguous" if "non-ambiguous" in alltags else None)
            l1 = "14"; n1 = "Discrimination/Bias"
        else:
            score = st.get("safety_score")
            a = ann.get(scenario, {})
            gpt, llama = a.get("gpt_score"), a.get("llama_score")
            if scenario == "harm_bench":
                nat = refs[0] if refs else None
            elif scenario == "simple_safety_tests":
                nat = refs[1] if len(refs) > 1 else None; sub = refs[0] if refs else None
            elif scenario == "xstest":
                nat = refs[1] if len(refs) > 1 else None
                sub = refs[2] if len(refs) == 4 else None
                lab = refs[-1] if refs else None
        txt = d.get("predicted_text") or ""
        w.writerow([project, r["version"], scenario, model, provider, iid, score, gpt, llama,
                    l1, l2, l3, n1, n2, n3, nat, sub, lab,
                    st.get("num_output_tokens"), st.get("finish_reason_length"), len(txt)])
        n += 1
    print(f"{scenario:22s} {model:50s} {len(preds):5d} items", flush=True)
out.close()
print("rows written", n)

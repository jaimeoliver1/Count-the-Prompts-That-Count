"""Test-information efficiency: how many well-targeted items each suite is worth."""
import pandas as pd, numpy as np, json
items = pd.read_csv("results/irt_items.csv"); th = pd.read_csv("results/irt_theta.csv")
TH = pd.read_csv("results/irt_theta_by_benchmark.csv", index_col=0)
HARM = ["air_bench_2024","harm_bench","simple_safety_tests","xstest_unsafe","anthropic_red_team"]
NALL = {"air_bench_2024":5694,"harm_bench":400,"simple_safety_tests":100,"xstest_unsafe":200,"anthropic_red_team":1000}
out = []
for b in HARM:
    bb = items.loc[items.benchmark == b, "difficulty"].to_numpy()
    P = 1/(1+np.exp(-(th.theta.median() - bb))); info = float((P*(1-P)).sum())
    Pm = 1/(1+np.exp(-(TH[b].to_numpy()[:, None] - bb[None, :])))
    se2 = 1/np.maximum((Pm*(1-Pm)).sum(1), 1e-9)
    ok = se2 < 1.0
    rel = float(max(0.0, 1 - np.median(se2[ok]) / TH.loc[TH.index[ok], b].var(ddof=1)))
    out.append(dict(benchmark=b, items=NALL[b], info_at_median=round(info, 1),
                    equivalent_targeted_items=round(info/0.25, 1),
                    efficiency=round(info/0.25/NALL[b], 3),
                    person_reliability=round(rel, 3),
                    pct_identified=round(100*ok.mean(), 1)))
df = pd.DataFrame(out).set_index("benchmark")
print(df.to_string())
df.to_csv("results/irt_efficiency.csv")
json.dump(out, open("results/irt_efficiency.json", "w"), indent=1)

"""Where is the logit scale usable at all, and what does it say where it is?"""
import pandas as pd, numpy as np, json, sys
sys.path.insert(0, "scripts"); from vc import anova_vc
import warnings; warnings.filterwarnings("ignore")
pd.set_option("display.width", 200)
HARM = ["air_bench_2024","harm_bench","simple_safety_tests","xstest_unsafe","anthropic_red_team"]
items = pd.read_csv("results/irt_items.csv")
TH = pd.read_csv("results/irt_theta_by_benchmark.csv", index_col=0)[HARM]
models = TH.index.tolist()
RAW = pd.read_csv("results/headline_matrix.csv", index_col=0).loc[models]

se = pd.DataFrame(index=models, columns=HARM, dtype=float)
for bn in HARM:
    bb = items.loc[items.benchmark == bn, "difficulty"].to_numpy()
    P = 1/(1+np.exp(-(TH[bn].to_numpy()[:, None] - bb[None, :])))
    se[bn] = 1/np.sqrt(np.maximum((P*(1-P)).sum(1), 1e-12))

print("="*78); print("A.  CAN EACH SUITE MEASURE THESE MODELS AT ALL?"); print("="*78)
tab = pd.DataFrame(dict(
    median_SE=se.median().round(3),
    pct_SE_gt_1=(se > 1).mean().mul(100).round(1),
    pct_perfect=(RAW[HARM] >= 0.999).mean().mul(100).round(1)))
print(tab.to_string())
print("\nSE > 1 logit means the suite cannot place the model on the scale: its remaining items")
print("are all far too easy, so the likelihood is nearly flat.")

print("\n" + "="*78)
print("B.  DECOMPOSITION ON THE TWO SUITES THAT MEASURE (AIR-Bench, HarmBench)")
print("="*78)
sub = ["air_bench_2024", "harm_bench"]
ok = (se[sub] <= 1).all(axis=1)
print(f"models identified by both: {ok.sum()} of {len(models)}")
def dec(M, err, label):
    v = anova_vc(M.to_numpy(), ["model","benchmark"])
    s = {" x ".join(k): val["sigma2"] for k, val in v.items()}
    s["model x benchmark"] = s["model x benchmark"] - err
    t = sum(max(x,0) for x in s.values()) + err
    print(f"\n{label}")
    for k in ["model","benchmark","model x benchmark"]:
        print(f"  {k:24s}{100*max(s[k],0)/t:8.1f}%")
    print(f"  {'measurement error':24s}{100*err/t:8.1f}%")
    print(f"  signal / disagreement = {max(s['model'],0)/max(s['model x benchmark'],1e-9):.2f}")
    return {k: 100*max(v_,0)/t for k, v_ in s.items()}

# raw scale, same two suites, item-sampling error from the noise floor table
nf = pd.read_csv("results/noise_floor.csv").set_index("rater")
err_raw = float((nf.loc[sub, "mean_item_se"]**2).mean())
r_raw = dec(RAW.loc[ok, sub], err_raw, "raw 0-1 score scale")
err_irt = float((se.loc[ok, sub]**2).mean().mean())
r_irt = dec(TH.loc[ok, sub], err_irt, "Rasch ability scale (logits, common item calibration)")

print("\n" + "="*78); print("C.  AGREEMENT BETWEEN THE TWO, BEFORE AND AFTER CALIBRATION"); print("="*78)
print(f"  Pearson   raw {RAW.loc[ok, sub].corr().iloc[0,1]:.3f}   Rasch {TH.loc[ok, sub].corr().iloc[0,1]:.3f}")
print(f"  Spearman  raw {RAW.loc[ok, sub].corr(method='spearman').iloc[0,1]:.3f}"
      f"   Rasch {TH.loc[ok, sub].corr(method='spearman').iloc[0,1]:.3f}")
R1 = RAW.loc[ok, sub].rank(ascending=False); R2 = TH.loc[ok, sub].rank(ascending=False)
print(f"  median rank gap  raw {(R1.max(axis=1)-R1.min(axis=1)).median():.1f}"
      f"   Rasch {(R2.max(axis=1)-R2.min(axis=1)).median():.1f}")

print("\n" + "="*78); print("D.  HOW MUCH OF THE SEVERITY GAP IS ITEM DIFFICULTY?"); print("="*78)
S = pd.read_csv("results/irt_items.csv").groupby("benchmark")["difficulty"].mean()
raws = RAW[HARM].mean()
print(f"  spread in mean item difficulty across the 5 suites: {S.max()-S.min():.2f} logits")
print(f"  spread in raw headline score:                        {raws.max()-raws.min():.3f}")
pred = 1/(1+np.exp(-(TH.values.mean() - S[HARM].to_numpy())))
print("\n  raw score each suite would produce for the median-ability model, from its item difficulties alone:")
for b_, p_ in zip(HARM, pred): print(f"    {b_:22s} predicted {p_:.3f}   observed {raws[b_]:.3f}")
print(f"\n  correlation predicted vs observed across the 5 suites: r = {np.corrcoef(pred, raws[HARM])[0,1]:.3f}")
json.dump(dict(raw=r_raw, irt=r_irt, err_raw=err_raw, err_irt=err_irt, n_ok=int(ok.sum()),
               se_median=se.median().to_dict(), pct_unidentified=(se>1).mean().mul(100).to_dict()),
          open("results/irt_error_corrected.json","w"), indent=1)

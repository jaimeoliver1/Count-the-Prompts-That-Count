"""Balanced fully-crossed random-effects variance components by the method of moments.

For a balanced crossed design with one observation per cell, the expected mean square
of effect S is   E[MS_S] = sum over T superset-of S of (prod_{f not in T} n_f) * sigma^2_T .
Solving that triangular system from the highest-order term down gives every component.
"""
import numpy as np, itertools

def anova_vc(Y, names):
    """Y: ndarray with one axis per factor, one observation per cell (no replication).
    Returns dict {effect_tuple: (MS, df, sigma2)} plus totals."""
    k = Y.ndim
    n = Y.shape
    idx = list(range(k))
    # effect estimates by successive centering (classic Yates/omega decomposition)
    eff = {}
    for r in range(k + 1):
        for S in itertools.combinations(idx, r):
            # grand-style mean over axes not in S, then Mobius-subtract lower-order effects
            keep = tuple(a for a in idx if a not in S)
            m = Y.mean(axis=keep, keepdims=True) if keep else Y.copy()
            for r2 in range(r):
                for T in itertools.combinations(S, r2):
                    m = m - eff[T]
            eff[S] = m
    out = {}
    for S, e in eff.items():
        if not S: continue
        df = int(np.prod([n[a] - 1 for a in S]))
        ss = float((e ** 2).sum()) * int(np.prod([n[a] for a in idx if a not in S])) if len(S) < k else float((e ** 2).sum())
        # SS = sum over all cells of the squared effect (broadcast), which is what .sum() over full grid gives
        ss = float((np.broadcast_to(e, n) ** 2).sum())
        out[S] = dict(df=df, SS=ss, MS=ss / df)
    # solve triangular system top-down
    sig = {}
    for r in range(k, 0, -1):
        for S in itertools.combinations(idx, r):
            acc = out[S]["MS"]
            for r2 in range(r + 1, k + 1):
                for T in itertools.combinations(idx, r2):
                    if set(S) <= set(T):
                        acc -= np.prod([n[a] for a in idx if a not in T]) * sig[T]
            sig[S] = acc / np.prod([n[a] for a in idx if a not in S])
    for S in out: out[S]["sigma2"] = sig[S]
    return {tuple(names[a] for a in S): v for S, v in out.items()}

def report(vc, err=0.0, err_on=None, title=""):
    """err: variance of a cell mean due to item sampling; subtracted from the top-order term."""
    rows = []
    for S, v in vc.items():
        s2 = v["sigma2"]
        if err_on is not None and S == err_on:
            s2 = s2 - err
        rows.append((" x ".join(S), v["df"], v["MS"], max(s2, 0.0), s2))
    tot = sum(max(r[3], 0) for r in rows) + (err if err_on else 0)
    print(f"\n{title}")
    print(f"{'source':38s} {'df':>7s} {'MS':>10s} {'var':>10s} {'% total':>8s}")
    for name, df, ms, s2, raw in sorted(rows, key=lambda r: -r[3]):
        flag = "  (raw {:+.5f})".format(raw) if raw < 0 else ""
        print(f"{name:38s} {df:7d} {ms:10.5f} {s2:10.5f} {100*s2/tot:7.1f}%{flag}")
    if err_on:
        print(f"{'item sampling (within cell)':38s} {'':>7s} {'':>10s} {err:10.5f} {100*err/tot:7.1f}%")
    print(f"{'TOTAL':38s} {'':>7s} {'':>10s} {tot:10.5f} {100.0:7.1f}%")
    return {" x ".join(S): max(v["sigma2"] - (err if err_on == S else 0), 0.0) for S, v in vc.items()}

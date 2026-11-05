"""Search for the largest categorical palette that passes the all-pairs gate (scatter form).
Colors are generated in OKLCH inside the documented lightness band and chroma floor, then
handed to the skill's validator, which is the authority."""
import numpy as np, subprocess, itertools, json, sys

def oklch_to_hex(L, C, h_deg):
    h = np.deg2rad(h_deg); a, b = C*np.cos(h), C*np.sin(h)
    l_ = L + 0.3963377774*a + 0.2158037573*b
    m_ = L - 0.1055613458*a - 0.0638541728*b
    s_ = L - 0.0894841775*a - 1.2914855480*b
    l, m, s = l_**3, m_**3, s_**3
    r =  4.0767416621*l - 3.3077115913*m + 0.2309699292*s
    g = -1.2684380046*l + 2.6097574011*m - 0.3413193965*s
    bb=  -0.0041960863*l - 0.7034186147*m + 1.7076147010*s
    def enc(x):
        x = np.clip(x, 0, 1)
        return np.where(x <= 0.0031308, 12.92*x, 1.055*x**(1/2.4) - 0.055)
    rgb = np.array([enc(r), enc(g), enc(bb)])
    if np.any(np.array([r, g, bb]) < -0.002) or np.any(np.array([r, g, bb]) > 1.002):
        return None                                    # out of sRGB gamut
    return "#%02x%02x%02x" % tuple(int(round(v*255)) for v in rgb)

VAL = "/private/tmp/claude-501/bundled-skills/2.1.273/42863fa3860aba8bddbe24c0accece3a/dataviz/scripts/validate_palette.js"
def check(hexes, mode="light"):
    out = subprocess.run(["node", VAL, ",".join(hexes), "--mode", mode, "--pairs", "all"],
                         capture_output=True, text=True).stdout
    return ("ALL CHECKS PASS" in out), out

best = None
for n in range(8, 2, -1):
    found = False
    for L in [0.62, 0.58, 0.66, 0.54, 0.70]:
        for C in [0.16, 0.14, 0.18, 0.12]:
            for off in range(0, 360, 15):
                hs = [(off + i*360/n) % 360 for i in range(n)]
                cols = [oklch_to_hex(L, C, h) for h in hs]
                if any(c is None for c in cols): continue
                ok, _ = check(cols)
                if ok:
                    ok2, _ = check(cols, "dark")
                    best = dict(n=n, L=L, C=C, offset=off, colors=cols, dark_ok=ok2)
                    found = True; break
            if found: break
        if found: break
    if found: break

if best:
    print(f"largest all-pairs-passing set: n={best['n']}  L={best['L']} C={best['C']} hue offset={best['offset']}")
    print("colors:", ",".join(best["colors"]))
    print("dark mode also passes:", best["dark_ok"])
    _, rep = check(best["colors"]); print(rep)
    json.dump(best, open("data/provider_palette.json","w"), indent=1)
else:
    print("no all-pairs set found down to n=3")

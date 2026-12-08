"""Compares the models in the trade-off between coverage, distance of the target audience, and distance of the MMUs."""
import csv, sys, itertools
from collections import defaultdict

UF18 = "AC AM BA CE ES GO MA MG MS MT PA PE PR RJ RN RS SC SP".split()
CRIT = [("coverage_pct", +1), ("avg_audience_dist_km", -1), ("mmu_dist_km", -1)]


def carregar(path, ufs, modelos=None):
    T = defaultdict(dict)
    for r in csv.DictReader(open(path)):
        if r["state"] in ufs and (modelos is None or r["variant"] in modelos):
            T[r["state"]][r["variant"]] = {k: float(r[k]) for k, _ in CRIT} | {"prov": float(r["expected_coverage_pct"])}
    return T


def minmax(T, w):
    """Performance index (PI): mean over the states of the weighted sum of the criteria normalized to 0..1 (1 = best)."""
    tot = defaultdict(float)
    for uf, mods in T.items():
        for (k, sgn), wk in zip(CRIT, w):
            v = {m: x[k] for m, x in mods.items()}
            lo, hi = min(v.values()), max(v.values())
            for m, x in v.items():
                s = 1.0 if hi == lo else ((x - lo) if sgn > 0 else (hi - x)) / (hi - lo)
                tot[m] += wk * s / len(T)
    return dict(tot)


def topsis(T, w):
    tot = defaultdict(float)
    for uf, mods in T.items():
        dp, dn = defaultdict(float), defaultdict(float)
        for (k, sgn), wk in zip(CRIT, w):
            v = {m: x[k] for m, x in mods.items()}
            nrm = sum(a * a for a in v.values()) ** 0.5 or 1
            z = {m: wk * a / nrm for m, a in v.items()}
            best = max(z.values()) if sgn > 0 else min(z.values())
            worst = min(z.values()) if sgn > 0 else max(z.values())
            for m in z:
                dp[m] += (z[m] - best) ** 2; dn[m] += (z[m] - worst) ** 2
        for m in mods:
            den = dp[m] ** .5 + dn[m] ** .5
            tot[m] += (dn[m] ** .5 / den if den else 1.0) / len(T)
    return dict(tot)


def ranks(T, w):
    """Weighted mean rank (1 = best), robust to outliers."""
    tot = defaultdict(float)
    for uf, mods in T.items():
        for (k, sgn), wk in zip(CRIT, w):
            v = sorted(mods, key=lambda m: -sgn * mods[m][k])
            for m in mods:  # mean rank for ties
                eq = [i for i, mm in enumerate(v) if mods[mm][k] == mods[m][k]]
                tot[m] -= wk * (sum(eq) / len(eq) + 1) / len(T)
    return dict(tot)


def pareto(T):
    """Fraction of states in which the model is non-dominated."""
    nd = defaultdict(int)
    for uf, mods in T.items():
        for m, a in mods.items():
            dom = any(all(sg * b[k] >= sg * a[k] for k, sg in CRIT) and any(sg * b[k] > sg * a[k] for k, sg in CRIT)
                      for mm, b in mods.items() if mm != m)
            nd[m] += not dom
    return nd


def simplex(passo=0.05):
    n = round(1 / passo)
    for i in range(n + 1):
        for j in range(n + 1 - i):
            yield (i / n, j / n, (n - i - j) / n)


# Models with closed routing (MULARP, HMULARP) and heuristics are not included in the comparison.
EXCLUIR = {"MULARP", "HMULARP", "HMULAORP", "MULARP-NA"}


def remover(T, excl):
    for uf in T:
        for m in list(T[uf]):
            if m in excl:
                del T[uf][m]
    return T


def agregados(path, ufs, m):
    v = [r for r in csv.DictReader(open(path)) if r["variant"] == m and r["state"] in ufs]
    f = lambda r, k: float(r[k])
    dem = sum(f(r, "total_demand") for r in v); at = sum(f(r, "served") for r in v)
    gaps = [f(r, "final_gap_pct") for r in v if r["final_gap_pct"] not in ("", "None")]
    return dict(coverage_pct=round(100 * at / dem, 2),
                expected_coverage_pct=round(sum(f(r, "expected_coverage_pct") * f(r, "total_demand") for r in v) / dem, 2),
                avg_audience_dist_km=round(sum(f(r, "avg_audience_dist_km") * f(r, "served") for r in v) / at, 2),
                total_mmu_dist_km=round(sum(f(r, "mmu_dist_km") for r in v)),
                avg_gap_pct=round(sum(gaps) / len(gaps), 2) if gaps else 0.0)


def ranking(path, ufs, excl):
    T = remover(carregar(path, ufs), excl)
    W = (1 / 3, 1 / 3, 1 / 3)
    idg, top, rk, nd = minmax(T, W), topsis(T, W), ranks(T, W), pareto(T)
    ws = list(simplex()); win = defaultdict(int)
    for w in ws:
        s = minmax(T, w); win[max(s, key=s.get)] += 1
    vit = defaultdict(int)
    for uf in T:
        s = minmax({uf: T[uf]}, W); vit[max(s, key=s.get)] += 1
    linhas = []
    for m in sorted(idg, key=lambda m: -idg[m]):
        linhas.append(dict(variant=m, PI=round(idg[m], 4), TOPSIS=round(top[m], 4), average_rank=round(-rk[m], 2),
                           non_dominated_states=nd[m], best_pi_states=vit[m],
                           pct_weights_1st=round(100 * win[m] / len(ws), 1), **agregados(path, ufs, m)))
    return T, linhas


def tabela_tex(linhas, n_uf, saida):
    L = [r"\begin{table}[htbp]", r"\centering",
         r"\caption{Comparison of the open-routing variants in the %d states: coverage, distance traveled by the target audience, and distance traveled by the MMUs.}" % n_uf,
         r"\label{tab:model-comparison}", r"\begin{tabular}{lrrrrrr}", r"\toprule",
         r"Variant & Coverage (\%) & Audience dist. (km) & MMU dist. (km) & Average rank & Non-dominated & PI \\", r"\midrule"]
    for r in linhas:
        L.append(f"{r['variant']} & {r['coverage_pct']:.2f} & {r['avg_audience_dist_km']:.2f} & {r['total_mmu_dist_km']:,} & "
                 f"{r['average_rank']:.2f} & {r['non_dominated_states']}/{n_uf} & {r['PI']:.3f} \\\\")
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    open(saida, "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    path = sys.argv[1]
    _, linhas = ranking(path, UF18, EXCLUIR)
    with open("variant_ranking.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0])); w.writeheader(); w.writerows(linhas)
    tabela_tex(linhas, len(UF18), "ranking_table.tex")
    print(f"{'variant':12} {'PI':>6} {'TOPSIS':>7} {'rank':>6} {'Pareto':>7} {'best':>5} {'%1st':>6} {'cov%':>6} {'kmAud':>6} {'kmMMU':>7} {'gap':>5}")
    for r in linhas:
        print(f"{r['variant']:12} {r['PI']:6.3f} {r['TOPSIS']:7.3f} {r['average_rank']:6.2f} {r['non_dominated_states']:4d}/18 "
              f"{r['best_pi_states']:5d} {r['pct_weights_1st']:5.1f}% {r['coverage_pct']:6.2f} {r['avg_audience_dist_km']:6.2f} "
              f"{r['total_mmu_dist_km']:7d} {r['avg_gap_pct']:5.2f}")
    print("\nWinner by weights (wCoverage, wAudience, wMMU):")
    T = remover(carregar(path, UF18), EXCLUIR)
    for w in [(1, 0, 0), (0, 1, 0), (0, 0, 1), (.5, .25, .25), (.25, .5, .25), (.25, .25, .5), (.6, .3, .1), (.4, .4, .2)]:
        s = minmax(T, w); o = sorted(s, key=lambda m: -s[m])
        print(f"  {w}: {o[0]} ({s[o[0]]:.3f}), 2nd {o[1]} ({s[o[1]]:.3f})")
    venc = linhas[0]["variant"]; regioes = defaultdict(list)
    for w in simplex():
        s = minmax(T, w); b = max(s, key=s.get)
        if b != venc:
            regioes[b].append(w)
    print(f"\nWeight combinations in which {venc} is not ranked 1st:")
    for m, ws in regioes.items():
        print(f"  {m}: {len(ws)} | wC {min(w[0] for w in ws):.2f}-{max(w[0] for w in ws):.2f}"
              f" | wd {min(w[1] for w in ws):.2f}-{max(w[1] for w in ws):.2f}"
              f" | wl {min(w[2] for w in ws):.2f}-{max(w[2] for w in ws):.2f}")

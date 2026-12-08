"""Extracts, for each (model, state), the coverage, the distance of the target audience, and the distance of the MMUs.

  - the coverage uses the totals reported by the solver itself, when available;
  - the distance of the target audience is the weighted average (screenings x km) over the printed allocations.

Usage: python3 extract.py [output.csv] [--results FOLDER] [--instances FOLDER]
"""
import argparse, csv, os, re, sys, glob

# paths relative to the folder of this script
AQUI = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(AQUI, "All_results")
INST = os.path.join(AQUI, "..", "MULAORP_models", "MULAORP-14", "instancias")
FATOR = 0.28 / 60  # decay of the service probability: p(d) = 1 - FATOR*d


def ler_instancia(uf):
    tok = open(os.path.join(INST, f"{uf}.txt")).read().split()
    n = int(tok[0]); pos = 3 + 3 * n  # n, cap, p, hosts, depot, r
    dem = [float(x) for x in tok[pos:pos + n]]; pos += n
    d = [[float(x) for x in tok[pos + i * n: pos + (i + 1) * n]] for i in range(n)]
    nomes = [l.strip() for l in open(os.path.join(INST, f"nomes-{uf}.txt"), encoding="utf-8", newline="\n") if l.strip()]
    assert len(nomes) == n, (uf, len(nomes), n)
    return {nm: k for k, nm in enumerate(nomes)}, dem, d


NUM = r"(-?\d+(?:\.\d+)?(?:e[+-]?\d+)?)"
re_fixo = re.compile(r"^(.+?) tem " + NUM + r" mamografos")
re_cidade = re.compile(r"^\s*(.+?)\s*\(" + NUM + r"(?:/" + NUM + r")?\)\s*$")
re_hcidade = re.compile(r"^\s+(.+?):\s*" + NUM + r"/" + NUM + r" exames")
re_carreta = re.compile(r"^A carreta d[ao] (?:cidade|municipio) (.+?) faz")
re_dist_dep = re.compile(r"^Distancia da rota realizada pela MMU d[ao] (?:deposito|sede de MMUs) (.+?): " + NUM)
re_dist_int = re.compile(r"^Distancia da rota da MMU: " + NUM)
re_dist_tot = re.compile(r"^Distancia total(?: das rotas| todas as MMUs)?: " + NUM)
re_hmmu = re.compile(r"^MMU de (.+?):\s*$")
re_hdist = re.compile(r"^Distancia: " + NUM + " km")
re_gap = re.compile(r"(\d+\.\d+)%\s*$")
re_tempo = re.compile(r"^Total \(root\+branch&cut\) =\s*" + NUM)
re_rep = re.compile(r"^(Demanda atendida|Demanda provavelmente atendida|Demanda maxima possivel de atender|"
                    r"Capacidade de atendimento|Demanda atendida pelos mamografos fixos|Demanda atendida pelas MMUs)"
                    r" = " + NUM)
re_hrep = re.compile(r"^Cobertura (possivel|provavel de) " + NUM)


def parse(path, idx, dem, d):
    fixo, mmu = [], []  # (host/depot, municipality, screenings)
    dist_mmu, rep = {}, {}
    modo = sede = dep = None
    iniciado = False
    gap, tempo = None, 0.0
    for raw in open(path, encoding="utf-8", errors="replace", newline="\n"):
        l = raw.replace("\r", "").rstrip("\n")
        s = l.strip()
        if m := re_tempo.match(s):
            tempo += float(m.group(1)); continue
        if s.startswith("Demanda total do estado") or s.startswith("Cobertura possivel") or re_fixo.match(s):
            iniciado = True
        if not iniciado:
            if (m := re_gap.search(s)) and s[:1] in "* 0123456789":
                gap = float(m.group(1))
            continue
        if m := re_rep.match(s):
            rep[m.group(1)] = float(m.group(2)); continue
        if m := re_hrep.match(s):
            rep["Cobertura " + m.group(1)] = float(m.group(2)); continue
        if m := re_dist_tot.match(s):
            rep["dist_total"] = float(m.group(1)); continue
        if m := re_fixo.match(s):
            modo, sede = "fixo", m.group(1).strip(); continue
        if m := re_carreta.match(s):
            modo, dep = "mmu", m.group(1).strip(); continue
        if m := re_hmmu.match(s):
            modo, dep = None, m.group(1).strip(); continue
        if s.startswith("Municipios atendidos"):
            modo = "hmmu"; continue
        if m := re_dist_dep.match(s):
            dist_mmu[m.group(1).strip()] = float(m.group(2)); continue
        if m := re_dist_int.match(s):
            dist_mmu[dep] = float(m.group(1)); continue
        if (m := re_hdist.match(s)) and dep:
            dist_mmu[dep] = float(m.group(1)); continue
        if s.lower().startswith("taxa de utilizacao") and modo in ("fixo", "mmu"):
            modo = None; continue
        if s.startswith("---"):
            if modo == "hmmu": modo = None
            continue
        if modo == "hmmu" and (m := re_hcidade.match(l)):
            mmu.append((dep, m.group(1).strip(), float(m.group(2)))); continue
        if modo in ("fixo", "mmu") and (m := re_cidade.match(l)):
            (fixo if modo == "fixo" else mmu).append(
                (sede if modo == "fixo" else dep, m.group(1).strip(), float(m.group(2))))
    if not fixo and not mmu:
        return None
    falt = {nm for a, c, _ in fixo + mmu for nm in (a, c) if nm not in idx}
    if falt:
        raise ValueError(f"names not found in {path}: {falt}")

    total = sum(dem)
    imp_fixo = sum(q for *_, q in fixo)
    imp_mmu = sum(q for *_, q in mmu)
    pkm = sum(q * d[idx[s]][idx[c]] for s, c, q in fixo)
    pfix = sum(q * max(0.0, 1 - FATOR * d[idx[s]][idx[c]]) for s, c, q in fixo)
    acima60 = sum(q for s, c, q in fixo if d[idx[s]][idx[c]] > 60)

    # solver totals (source of truth, when available)
    atendida = rep.get("Demanda atendida", rep.get("Demanda maxima possivel de atender", rep.get("Cobertura possivel")))
    at_mmu = rep.get("Demanda atendida pelas MMUs")
    if atendida is None:
        atendida = imp_fixo + imp_mmu
    if at_mmu is None:
        at_mmu = imp_mmu
    at_fixo = atendida - at_mmu
    km_mmu = rep.get("dist_total", sum(dist_mmu.values()))

    media_fixo = pkm / imp_fixo if imp_fixo else 0.0
    prob_fixo = pfix / imp_fixo if imp_fixo else 0.0
    return dict(
        total_demand=total,
        served=atendida, served_fixed=at_fixo, served_mmu=at_mmu,
        coverage_pct=100 * atendida / total,
        # probable coverage, with the same decay for all the models
        expected_coverage_pct=100 * (at_fixo * prob_fixo + at_mmu) / total,
        avg_audience_dist_km=media_fixo * at_fixo / atendida,  # mean km per served screening (MMU = 0 km)
        avg_fixed_dist_km=media_fixo,
        max_audience_dist_km=max((d[idx[s]][idx[c]] for s, c, q in fixo if q > 0), default=0),
        pct_fixed_over_60km=100 * acima60 / imp_fixo if imp_fixo else 0.0,
        mmu_dist_km=km_mmu,
        mmu_km_per_1000_mmu_screenings=1000 * km_mmu / at_mmu if at_mmu else 0.0,
        active_mmu_routes=sum(1 for v in dist_mmu.values() if v > 0),
        time_s=tempo, final_gap_pct=gap,
        pct_printed_allocation=100 * (imp_fixo + imp_mmu) / atendida if atendida else 0.0,
        reported_expected_coverage=rep.get("Demanda provavelmente atendida", rep.get("Cobertura provavel de")),
    )


def main(saida):
    cache, linhas = {}, []
    for pasta in sorted(glob.glob(os.path.join(RES, "Results_*"))):
        modelo = os.path.basename(pasta).replace("Results_", "")
        # only the coverage-maximization variants with open routing used in the analysis:
        # heuristics, MULARP/MULARP-NA (closed routing), and
        # MULAORP-5/8/13 (distance minimization, applied to other states) are left out
        if modelo.startswith(("H", "MULARP")) or modelo in ("MULAORP-5", "MULAORP-8", "MULAORP-13"):
            continue
        for f in sorted(glob.glob(os.path.join(pasta, "Results-*.txt"))):
            uf = re.search(r"Results-([A-Z]{2})-", os.path.basename(f)).group(1)
            if uf not in cache:
                cache[uf] = ler_instancia(uf)
            r = parse(f, *cache[uf])
            if r is None:
                print("no solution:", os.path.relpath(f, RES), file=sys.stderr); continue
            linhas.append(dict(variant=modelo, state=uf, file=os.path.relpath(f, RES), **r))
    with open(saida, "w", newline="", encoding="utf-8") as fo:
        w = csv.DictWriter(fo, fieldnames=list(linhas[0].keys()))
        w.writeheader(); w.writerows(linhas)
    print(len(linhas), "rows")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("output", nargs="?", default="data_by_state.csv", help="output CSV")
    ap.add_argument("--results", default=RES, help="folder with the Results_<variant> subfolders (default: %(default)s)")
    ap.add_argument("--instances", default=INST, help="folder with XX.txt and nomes-XX.txt (default: %(default)s)")
    args = ap.parse_args()
    RES, INST = os.path.abspath(args.results), os.path.abspath(args.instances)
    for p in (RES, INST):
        if not os.path.isdir(p):
            sys.exit(f"folder not found: {p}")
    main(args.output)

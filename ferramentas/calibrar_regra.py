"""Mede a regra do padrão, as fases e o erro do cálculo com dados reais (m3). Escreve tabelas em Markdown.

Uso:  python ferramentas/calibrar_regra.py 2024_Italian_Grand_Prix_R      (cerca de 30 s)

Quatro perguntas, com as mesmas funções que a app usa:
  1. Quantos padrões dá cada regra, a do m2 e a do m3, entre companheiros de equipa?
  2. Quantos "padrões" aparecem quando não há diferença nenhuma? (falsos padrões)
  3. O tempo por fase aponta para o sítio certo com cada definição de fronteiras?
  4. O tempo calculado num troço bate certo com o oficial de cada setor?
"""
import os
import sys
from dataclasses import replace

import numpy as np
import pandas as pd

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8")

import analise  # noqa: E402
import config  # noqa: E402
from formato_dados import alinhar, carregar  # noqa: E402
from vistas import nomes, num  # noqa: E402

REPETICOES = 60


def padroes(an, ref="A", comp="B") -> pd.Series:
    return analise.consistencia(an, ref, comp, analise.Filtros())["Estado"] == "padrao"


def com_regra(regra: str, f, *args):
    antes, config.REGRA_PADRAO = config.REGRA_PADRAO, regra
    try:
        return f(*args)
    finally:
        config.REGRA_PADRAO = antes


def voltas_comparaveis(an, ref: str, comp: str) -> str:
    """'30 de 45' na corrida, contando também as dos pares que têm menos do que VOLTAS_MIN; '5 e 5' na qualificação."""
    antes, config.VOLTAS_MIN = config.VOLTAS_MIN, 1
    try:
        b = analise.base_comparacao(an, ref, comp)
    finally:
        config.VOLTAS_MIN = antes
    if b.impedimento:
        return f"0 de {b.comuns}"
    return f"{len(b.voltas_ref)} de {b.comuns}" if b.emparelhada else f"{len(b.voltas_ref)} e {len(b.voltas_comp)}"


def rotular(fases: pd.DataFrame, voltas, nome: str) -> pd.DataFrame:
    return fases[fases["LapNumber"].isin(voltas)].assign(Driver=nome)


def falsos_mesmo_piloto(pares: dict, n: int, rng) -> dict[str, float]:
    """Voltas de um piloto divididas ao acaso em dois grupos de n: não há diferença, qualquer padrão é falso."""
    out = {"m2": [], "margem": []}
    for an in pares.values():
        for p in an.fases["Driver"].unique():
            f = an.fases[an.fases["Driver"] == p]
            voltas = f["LapNumber"].unique()
            if len(voltas) < 2 * n:
                continue
            for _ in range(REPETICOES // 6):
                v = rng.permutation(voltas)[:2 * n]
                x = replace(an, fases=pd.concat([rotular(f, v[:n], "A"), rotular(f, v[n:], "B")]),
                            base=analise.Base(False, list(v[:n]), list(v[n:])))
                for regra in out:
                    out[regra].append(com_regra(regra, padroes, x).mean())
    return {k: 100 * float(np.mean(v)) for k, v in out.items() if v}


def falsos_volta_a_volta(pares: dict, bloco: int, rng) -> float:
    """Diferenças reais volta a volta, centradas em zero e com o sinal trocado ao acaso em blocos de voltas seguidas."""
    out = []
    for (ref, comp), an in pares.items():
        if not an.base.emparelhada or an.base.impedimento:
            continue
        d = analise.diferencas_por_volta(an, ref, comp, ["t_seg"])["t_seg"]
        d = d - d.median()
        zero = an.fases[(an.fases["Driver"] == ref) & an.fases["LapNumber"].isin(d.index)].assign(Driver="A", t_seg=0.0)
        for _ in range(REPETICOES):
            sinal = np.repeat(rng.choice([-1, 1], len(d) // bloco + 1), bloco)[:len(d)]
            troca = d.mul(sinal, axis=0).stack()
            b = zero.assign(Driver="B", t_seg=troca.reindex(pd.MultiIndex.from_frame(zero[["LapNumber", "Curva"]])).to_numpy())
            out.append(padroes(replace(an, fases=pd.concat([zero, b]))).mean())
    return 100 * float(np.mean(out)) if out else float("nan")


def tabela_fases(an_sessao, pares: dict) -> str:
    """Soma dos valores absolutos das fases face à diferença total, com cada definição de fronteiras."""
    linhas = []
    antes = config.FRONTEIRAS_FASES
    for modo, nome in (("piloto", "pontos de cada piloto (m2)"), ("referencia", "mesmo troço de pista (m3)")):
        config.FRONTEIRAS_FASES = modo
        soma, margem = [], []
        for ref, comp in pares:
            q = analise.comparar(analise.analisar(an_sessao, ref, comp, analise.Filtros()), ref, comp).loc[analise.FASES_COLUNAS]
            soma += list(q["dif"].abs().groupby("Curva").sum())
            margem += list(q["margem"].dropna())
        linhas.append(f"| {nome} | {num(np.median(soma), 2)} s | ±{num(np.median(margem), 2)} s |")
    config.FRONTEIRAS_FASES = antes
    return "\n".join(["| Fronteiras das fases | Soma das quatro diferenças, sem sinal (mediana) | Margem de erro por fase (mediana) |",
                      "|---|---|---|", *linhas])


def tabela_setores(an_sessao) -> str:
    """Erro do tempo calculado em cada setor, face ao oficial, em todas as voltas válidas da sessão.

    O fim de cada setor é um ponto fixo da pista: a mediana do sítio onde as voltas estavam quando o setor oficial acabou.
    """
    setores = ["Sector1Time", "Sector2Time", "Sector3Time"]
    por_volta = {k: g for k, g in alinhar(an_sessao, passo_m=config.PASSO_M).groupby(["Driver", "LapNumber"])}
    v = an_sessao.laps[an_sessao.laps["Valida"].astype(bool)].dropna(subset=setores)
    v = v[[k in por_volta for k in zip(v["Driver"], v["LapNumber"])]]
    voltas, oficial = [por_volta[k] for k in zip(v["Driver"], v["LapNumber"])], v[setores].to_numpy(float)
    fins = np.median([np.interp(f, g["t_s"], g["dist_m"]) for f, g in zip(oficial.cumsum(axis=1)[:, :2], voltas)], axis=0)
    t = np.array([np.interp(fins, g["dist_m"], g["t_s"]) for g in voltas])
    erro = pd.DataFrame(np.diff(np.column_stack([np.zeros(len(v)), t, v["LapTime"]]), axis=1) - oficial, columns=[1, 2, 3])
    piloto = erro.groupby(v["Driver"].to_numpy()).median()
    return "\n".join([f"| Setor ({len(v)} voltas) | Desvio-padrão do erro | 95 % das voltas até | Máximo | Erro que fica na mediana de um piloto (desvio-padrão; máximo) |",
                      "|---|---|---|---|---|",
                      *(f"| {s} | {num(erro[s].std())} s | {num(erro[s].abs().quantile(0.95))} s | {num(erro[s].abs().max(), 2)} s | "
                        f"{num(piloto[s].std())} s; {num(piloto[s].abs().max())} s |" for s in erro)])


def main(pasta: str) -> None:
    an = analise.aplicar_validade(carregar(os.path.join(RAIZ, "cache", "tabelas", pasta)), pasta.rpartition("_")[2])
    v = an.laps[an.laps["Valida"].astype(bool)]
    pares = {}
    for _, g in v.groupby("Team"):
        ps = list(g.groupby("Driver")["LapTime"].min().sort_values().index)
        if len(ps) >= 2:
            pares[ps[0], ps[1]] = analise.analisar(an, ps[0], ps[1], analise.Filtros())

    print(f"### {pasta.replace('_', ' ')}\n\n| Par (referência, comparado) | Voltas comparáveis | Padrões, regra do m2 | Padrões, regra do m3 |\n|---|---|---|---|")
    tot = {"m2": 0, "margem": 0}
    for (ref, comp), a in pares.items():
        base_m2 = com_regra("m2", analise.base_comparacao, a, ref, comp)
        txt = {}
        for regra, x in (("m2", replace(a, base=base_m2)), ("margem", a)):
            c = com_regra(regra, analise.consistencia, x, ref, comp, analise.Filtros())
            c = c[c["Estado"] == "padrao"]
            tot[regra] += len(c)
            txt[regra] = ", ".join(f"{nomes(a)[r.Curva]} {num(r.dif_med_s, 2, True)} s" for r in c.itertuples()) or "–"
        print(f"| {ref}, {comp} | {voltas_comparaveis(a, ref, comp)} | {txt['m2']} | {txt['margem']} |")
    print(f"| **Total** | | **{tot['m2']}** | **{tot['margem']}** |\n")

    rng = np.random.default_rng(1)
    linhas = []
    for n in (5, 20):
        r = falsos_mesmo_piloto(pares, n, rng)
        if r:
            linhas.append(f"| Mesmo piloto, {n} voltas contra outras {n} | {num(r['m2'], 1)} % | {num(r['margem'], 1)} % |")
    for bloco, nome in ((1, "voltas independentes"), (8, "blocos de 8 voltas seguidas")):
        x = falsos_volta_a_volta(pares, bloco, rng)
        if not np.isnan(x):
            linhas.append(f"| Volta a volta, {nome} | não se aplica | {num(x, 1)} % |")
    if linhas:                      # a qualificação não tem voltas suficientes por piloto para este teste
        print("| Sem diferença real: falsos padrões | Regra do m2 | Regra do m3 |\n|---|---|---|", *linhas, "", sep="\n")
    print(tabela_fases(an, pares), tabela_setores(an), sep="\n\n")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "2024_Italian_Grand_Prix_R")

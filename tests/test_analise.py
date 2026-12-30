"""Testes do plano carregar-sessao-analise-fastf1 (secção 8). Correm nas três sessões de teste."""
import numpy as np
import pandas as pd

import config
import analise
from formato_dados import referencia_sessao, alinhar, Analise


def test_T_A_fases_somam_o_segmento(sessao):
    """As quatro fases somam o tempo do segmento, medido independentemente nas fronteiras."""
    nome, an, ref, comp = sessao
    f = an.fases
    assert not f.empty, "sem fases"
    fases = f
    soma = fases[analise.FASES_COLUNAS].sum(axis=1)
    erro = np.abs(soma - fases["t_seg"]).max()
    assert erro <= config.TOLERANCIA_FASES_S, f"{nome}: erro máximo {erro:.6f} s"
    ordem = ((fases.d_ini_m <= fases.d_trav_m) & (fases.d_trav_m <= fases.d_apex_m)
             & (fases.d_apex_m <= fases.d_saida_m) & (fases.d_saida_m <= fases.d_fim_m))
    assert ordem.all(), f"{nome}: fronteiras fora de ordem em {(~ordem).sum()} segmentos"


def test_T_B_diferenca_final_igual_diferenca_de_tempos(sessao):
    """A diferença acumulada no fim da volta é a diferença entre os tempos de volta."""
    nome, an, ref, comp = sessao
    d = an.diferenca
    lap_ref = int(d["LapNumber_ref"].iloc[0])
    lap_comp = int(d["LapNumber_comp"].iloc[0])
    lt = an.laps.set_index(["Driver", "LapNumber"])["LapTime"]
    t_ref = float(lt.loc[(ref, lap_ref)])
    t_comp = float(lt.loc[(comp, lap_comp)])
    erro = abs(float(d["dif_s"].iloc[-1]) - (t_comp - t_ref))
    assert erro <= config.TOLERANCIA_VOLTA_S, f"{nome}: erro {erro:.4f} s"


def test_T_C_setores_perto_dos_oficiais(sessao):
    """Tempo reconstruído até à fronteira de setor, comparado com o tempo oficial do setor.

    Fronteira fixada pela volta de referência (em metros); mede-se o tempo que a volta
    comparada demora a chegar a essa distância (ver plans/…, D3). Critério: mediana ≤ 0,10 s
    e percentil 95 ≤ 0,30 s (D5: o máximo é reportado, não testado).
    """
    nome, an, ref, comp = sessao
    al = alinhar(Analise(laps=an.laps, car=an.car, pos=an.pos), passo_m=config.PASSO_M,
                 fonte="posicao", referencia=referencia_sessao(an))
    L = an.laps[an.laps["Valida"].astype(bool)]
    por_volta = {k: g.sort_values("dist_m") for k, g in al.groupby(["Driver", "LapNumber"])}
    vazia = al.iloc[:0]
    erros = []
    for _, r in L[L["Driver"] == ref].iterrows():
        dr = por_volta.get((ref, r["LapNumber"]), vazia)
        if dr.empty or pd.isna(r["Sector2SessionTime"]):
            continue
        b1 = np.interp(r["Sector1SessionTime"] - r["LapStartTime"], dr["t_s"], dr["dist_m"])
        b2 = np.interp(r["Sector2SessionTime"] - r["LapStartTime"], dr["t_s"], dr["dist_m"])
        for _, c in L[(L["Driver"] == comp)].iterrows():
            dc = por_volta.get((comp, c["LapNumber"]), vazia)
            if dc.empty or pd.isna(c["Sector1Time"]) or pd.isna(c["Sector2Time"]):
                continue
            erros.append(abs(np.interp(b1, dc["dist_m"], dc["t_s"]) - c["Sector1Time"]))
            erros.append(abs(np.interp(b2, dc["dist_m"], dc["t_s"]) - (c["Sector1Time"] + c["Sector2Time"])))
    assert len(erros) >= 10, f"{nome}: poucos pares para testar ({len(erros)})"
    e = np.array(erros)
    assert np.median(e) <= config.TOLERANCIA_SETOR_MEDIANA_S, f"{nome}: mediana {np.median(e):.3f} s"
    assert np.quantile(e, 0.95) <= config.TOLERANCIA_SETOR_MAXIMO_S, f"{nome}: p95 {np.quantile(e, 0.95):.3f} s"

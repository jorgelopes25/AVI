"""A regra do padrão e as recomendações, em casos em que se sabe a resposta certa."""
import os
import re
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

import analise
import app
import config
from formato_dados import existe

R, Q = "ILUSTRATIVO_R", "ILUSTRATIVO_Q"


def par(pasta: str, ref: str = "PLA", comp: str = "PLB", excluidas: tuple = ()):
    if not existe(os.path.join(app.TABELAS, pasta), "laps"):
        pytest.skip(f"sessão {pasta} não está em cache/")
    return app.par(pasta, ref, comp, None, excluidas)


def curva_em(an, fracao: float) -> int:
    """Curva cujo apex está mais perto desta fração da volta."""
    apex = an.fases.groupby("Curva")["d_apex_m"].median()
    return int((apex - fracao * an.alinhada["dist_m"].max()).abs().idxmin())


@pytest.mark.parametrize("pasta", [R, Q])
def test_encontra_a_diferenca_que_la_foi_posta(pasta):
    """PLB foi gerado mais lento aos 29 % e aos 58 % da volta (ferramentas/gerar_ilustrativo.py)."""
    an = par(pasta)
    c = an.consistencia.set_index("Curva")
    for fracao in (0.29, 0.58):
        r = c.loc[curva_em(an, fracao)]
        assert r["Estado"] == "padrao" and r["dif_med_s"] > 0.2, f"{pasta}, {fracao}: {r.to_dict()}"
    maior = an.prioridades["Curva"].iloc[0]
    assert maior == curva_em(an, 0.29), "a maior prioridade devia ser a curva mais prejudicada"


def test_encontra_o_ganho_que_la_foi_posto():
    """PLB foi gerado mais rápido aos 92 % da volta: é um ganho e não pode dar um cartão."""
    an = par(R)
    k = curva_em(an, 0.92)
    r = an.consistencia.set_index("Curva").loc[k]
    assert r["Estado"] == "padrao" and r["dif_med_s"] < 0
    assert k not in set(an.prioridades["Curva"])


def test_sem_diferenca_quase_nao_ha_padroes(sessao):
    """Cada piloto contra si próprio, volta n contra volta n + 1: não há diferença, por isso não pode haver padrões."""
    nome, an, ref, comp = sessao
    if not an.base.emparelhada:
        pytest.skip("só na corrida há voltas seguidas que cheguem")
    achados, total = 0, 0
    for p in (ref, comp):
        f = an.fases[an.fases["Driver"] == p]
        voltas = [n for n in np.unique(f["LapNumber"]) if n % 2 == 0 and n + 1 in set(f["LapNumber"])]
        a = f[f["LapNumber"].isin(voltas)].assign(Driver="A")
        b = f[f["LapNumber"].isin([n + 1 for n in voltas])]
        b = b.assign(Driver="B", LapNumber=b["LapNumber"] - 1)
        x = replace(an, fases=pd.concat([a, b]), base=analise.Base(True, voltas, voltas, len(voltas)))
        c = analise.consistencia(x, "A", "B", analise.Filtros())
        achados, total = achados + int((c["Estado"] == "padrao").sum()), total + len(c)
    assert achados <= max(1, 0.1 * total), f"{nome}: {achados} falsos padrões em {total}"


def test_pneus_diferentes_nao_dao_padroes():
    an = par(R)
    laps = an.laps.assign(Compound=np.where(an.laps["Driver"] == "PLB", "SOFT", an.laps["Compound"]))
    x = replace(an, laps=laps)
    x.base = analise.base_comparacao(x, "PLA", "PLB")
    c = analise.consistencia(x, "PLA", "PLB", analise.Filtros())
    assert "pneus" in x.base.impedimento
    assert (c["Estado"] == "nc").all() and (c["Motivo_nc"] == x.base.impedimento).all()


def test_tirar_voltas_tira_nos_dois_pilotos():
    antes, depois = par(R), par(R, excluidas=(("*", 3.0), ("*", 7.0)))
    assert {3.0, 7.0} <= set(antes.base.voltas_ref)
    assert set(depois.base.voltas_ref) == set(antes.base.voltas_ref) - {3.0, 7.0}


def test_corrida_confirma_a_qualificacao():
    an = par(Q)
    par(R)                                       # salta o teste se faltar a corrida
    p = {"sessao": Q, "ref": "PLA", "comp": "PLB", "composto": None, "limiar": 70, "excluidas": []}
    confirma = app.confirmacao(an, p)
    assert confirma[curva_em(an, 0.29)] and confirma[curva_em(an, 0.58)]


def test_todos_os_cartoes_dizem_o_que_experimentar(sessao):
    """Cada cartão tem uma ação com um valor (m2, V4-A), ou diz que nenhuma métrica se destaca."""
    nome, an, ref, comp = sessao
    for r in an.prioridades.itertuples():
        assert re.search(r"~[1-9]", r.Acao) or r.Acao == analise.SEM_METRICA, f"{nome}, curva {r.Curva}: {r.Acao}"
        assert r.Fase in {"", "Apex", *analise.NOMES_FASES.values()}
        assert 0 < r.confianca <= r.n_total


def diferencas(**difs) -> pd.DataFrame:
    """Comparação inventada de duas curvas, {medida: (na curva 1, na curva 2)}. O que não se indica não tem diferença."""
    q = pd.DataFrame({"dif": 0.0, "margem": 1.0}, index=pd.MultiIndex.from_product([analise.MEDIDAS, [1, 2]], names=["Medida", "Curva"]))
    for medida, valores in difs.items():
        q.loc[[(medida, 1), (medida, 2)], "dif"] = valores
    q.loc[analise.FASES_COLUNAS, "margem"] = 0.01
    return q


@pytest.mark.parametrize("difs, fase, acao", [
    # as três causas do m2: travagem, velocidade mínima e volta ao acelerador
    (dict(d_trav_m=(-10, 0)), "Travagem", "Atrasar o início da travagem ~10 m"),
    (dict(v_min_kmh=(-4, 0)), "Apex", "Levar mais ~4 km/h no apex"),
    (dict(d_saida_m=(15, 0)), "Saída", "Voltar ao acelerador máximo ~15 m mais cedo"),
    # várias ao mesmo tempo: conta a que pesa na fase onde se perde mais e, na mesma fase, a causa antes do resultado
    (dict(d_trav_m=(-20, 0), v_min_kmh=(-4, 0), t_saida=(0.1, 0)), "Apex", "Levar mais ~4 km/h no apex"),
    (dict(v_min_kmh=(-3, 0), v_saida_kmh=(-9, 0), t_saida=(0.1, 0)), "Apex", "Levar mais ~3 km/h no apex"),
    (dict(v_saida_kmh=(-4, 0)), "Saída", "Sair da curva com mais ~4 km/h"),
    # chega mais devagar à travagem: se já saiu mais devagar da curva anterior, é essa que se corrige
    (dict(v_trav_kmh=(-5, 0), v_saida_kmh=(0, -6)), "Aproximação", "Sair com mais ~6 km/h das curvas 4-5"),
    (dict(v_trav_kmh=(-5, 0), v_saida_kmh=(0, -1)), "Aproximação", "Ver a velocidade em reta: menos ~5 km/h à chegada"),
    (dict(v_trav_kmh=(-5, 0), v_saida_kmh=(0, 6)), "Aproximação", "Ver a velocidade em reta: menos ~5 km/h à chegada"),
    # diferenças que não custam tempo, ou pequenas de mais para se distinguirem do erro, não dão uma ação
    (dict(d_trav_m=(10, 0), t_trav=(0.1, 0)), "Travagem", analise.SEM_METRICA),
    (dict(v_min_kmh=(-1.5, 0), d_saida_m=(5, 0)), "", analise.SEM_METRICA),
])
def test_acao_do_cartao(difs, fase, acao):
    assert analise.recomendar(diferencas(**difs), 1, {1: "C1", 2: "C4-C5"}) == (fase, acao)


def test_volta_desenhada_e_tipica(sessao):
    """Os canais mostram uma volta parecida com a tabela de condução: velocidade mínima próxima e uma mudança que o piloto usa."""
    nome, an, ref, comp = sessao
    if not an.base.emparelhada:
        pytest.skip("na qualificação há poucas voltas por onde escolher")
    f = an.fases.set_index(["Driver", "LapNumber", "Curva"])
    v = analise.conducao(an, ref, comp)
    mudancas = an.fases[an.fases["LapNumber"].isin(an.base.voltas_ref)].groupby(["Driver", "Curva"])["mudanca_apex"]
    for k in an.consistencia["Curva"]:
        for p, volta in zip((ref, comp), analise.voltas_tipicas(an, ref, comp, k)):
            r, m = f.loc[(p, volta, k)], v[p].loc[k]
            assert abs(r["v_min_kmh"] - m["v_min_kmh"]) <= 8, f"{nome}, curva {k}, {p}: {r['v_min_kmh']:.0f} em vez de {m['v_min_kmh']:.0f} km/h"
            uso = (mudancas.get_group((p, k)) == r["mudanca_apex"]).mean()
            assert uso >= 0.25, f"{nome}, curva {k}, {p}: a {r['mudanca_apex']}ª só aparece em {uso:.0%} das voltas"


def test_mudanca_da_tabela_e_a_mais_usada(sessao):
    nome, an, ref, comp = sessao
    for (p, m), voltas in zip(analise.conducao(an, ref, comp).items(), (an.base.voltas_ref, an.base.voltas_comp)):
        f = an.fases[(an.fases["Driver"] == p) & an.fases["LapNumber"].isin(voltas)]
        for k, g in f.groupby("Curva")["mudanca_apex"]:
            contagem = g.value_counts()
            assert contagem[m.loc[k, "mudanca_apex"]] == contagem.max(), f"{nome}, curva {k}, {p}"


def test_segmentos_somam_o_tempo_oficial(sessao):
    """Os segmentos de cada volta somam o tempo de volta oficial: nenhum bocado de pista fica de fora nem conta duas vezes."""
    nome, an, ref, comp = sessao
    soma = an.fases.groupby(["Driver", "LapNumber"])["t_seg"].sum()
    oficial = an.laps.drop_duplicates(["Driver", "LapNumber"]).set_index(["Driver", "LapNumber"])["LapTime"].reindex(soma.index)
    assert (soma - oficial).abs().max() <= config.TOLERANCIA_FASES_S


def test_valores_de_conducao_batem_certo_com_as_diferencas(sessao):
    """Em todas as vistas, o valor de comp menos o de ref é a diferença anunciada."""
    nome, an, ref, comp = sessao
    q = analise.comparar(an, ref, comp)["dif"]
    v = analise.conducao(an, ref, comp)
    for medida in ("d_trav_m", "d_saida_m", "v_min_kmh", "v_trav_kmh", "v_saida_kmh"):
        dif = q.loc[medida].dropna()
        np.testing.assert_array_equal((v[comp][medida] - v[ref][medida]).loc[dif.index], analise.arredondar(dif))


def test_regras_do_m2_continuam_disponiveis(monkeypatch):
    """Os interruptores de config.py repõem as regras do relatório m2."""
    normal = par(R)
    monkeypatch.setattr(config, "REGRA_PADRAO", "m2")
    monkeypatch.setattr(config, "FRONTEIRAS_FASES", "piloto")
    an = analise.analisar(app.base(R), "PLA", "PLB", analise.Filtros())
    assert not an.base.emparelhada and set(an.consistencia["Estado"]) <= {"padrao", "nc"}
    np.testing.assert_allclose(an.fases[analise.FASES_COLUNAS].sum(axis=1), an.fases["t_seg"], atol=1e-3)
    assert list(an.consistencia["Curva"]) == list(normal.consistencia["Curva"])

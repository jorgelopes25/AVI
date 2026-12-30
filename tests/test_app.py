"""A comparação é coerente quando se trocam os pilotos, todas as vistas se desenham em qualquer curva e o que o browser
recebe para desenhar o circuito e os cartões bate certo com a análise."""
import json

import numpy as np
import pytest

import analise
import app
import vistas
from conftest import SESSOES


@pytest.mark.parametrize("pasta, nome", [("2024_Italian_Grand_Prix_R", "GP de Itália 2024, corrida"),
                                         ("2026_Monaco_Q", "GP do Mónaco 2026, qualificação"),      # nome curto (perfil_fastf1.py)
                                         ("ILUSTRATIVO_R", "Dados ilustrativos, corrida")])
def test_nome_da_sessao(pasta, nome):
    assert app.nome_sessao(pasta) == nome


def test_trocar_pilotos_inverte_a_diferenca(sessao):
    nome, an, ref, comp = sessao
    inv = analise.analisar(an, comp, ref, analise.Filtros())
    assert inv.diferenca["dif_s"].iloc[-1] == pytest.approx(-an.diferenca["dif_s"].iloc[-1], abs=1e-6)
    a, b = an.consistencia.set_index("Curva"), inv.consistencia.set_index("Curva")
    assert list(a.index) == list(b.index), "as curvas não podem depender do par"
    np.testing.assert_allclose(a["dif_med_s"], -b["dif_med_s"], atol=0.05)


def test_todas_as_vistas_em_todas_as_curvas(sessao):
    nome, an, ref, comp = sessao
    p = {"sessao": SESSOES[nome][0], "ref": ref, "comp": comp, "composto": None, "limiar": 70, "excluidas": []}
    for est in ("mediana", "melhor"):
        for so in (False, True):
            assert app.barras(an, {**p, "est": est, "so": so})
    for k in an.consistencia["Curva"].astype(int):
        for ver in app.VER.values():
            for est in ("mediana", "melhor"):
                assert ver(an, p, k, False, est)
            assert ver(an, p, k, True, "mediana")


@pytest.mark.parametrize("est", ["mediana", "melhor"])
def test_o_circuito_leva_os_numeros_da_analise(sessao, est):
    """O palco é desenhado no browser: os carros têm de chegar à meta com a diferença que está no topo."""
    nome, an, ref, comp = sessao
    c = json.loads(json.dumps(vistas.cena(an, ref, comp, est), allow_nan=False))      # o browser não lê NaN
    assert len({len(c[k]) for k in ("s", "x", "y", "t", "dif")}) == 1
    assert c["s"][0] == 0 and c["s"][-1] == pytest.approx(c["total"], abs=0.1)
    assert np.all(np.diff(c["t"]) > 0), "o tempo não anda para trás"
    assert c["dif"][-1] == pytest.approx(app.diferenca_total(an, {"ref": ref, "comp": comp}, est)[0], abs=1e-3)
    assert [k["curva"] for k in c["curvas"]] == sorted(an.consistencia["Curva"])
    for k in c["curvas"]:
        assert 0 < k["x"] < c["larg"] and 0 < k["y"] < c["alt"], "o número da curva cabe no desenho"
        assert k["ini"] <= k["janela"][0] < k["janela"][1] <= k["fim"]


def test_o_recorte_do_cartao_contem_a_fase(sessao):
    nome, an, ref, comp = sessao
    for k in an.consistencia["Curva"].astype(int):
        for fase in (*analise.NOMES_FASES.values(), "Apex", ""):
            r = vistas.recorte(an, ref, k, fase)
            assert r["ini"] <= r["de"] < r["ate"] <= r["fim"], (k, fase)


def test_ha_um_cartao_por_perda_consistente(sessao):
    """Os cartões são as curvas em que comp perde com padrão, da maior perda para a menor."""
    nome, an, ref, comp = sessao
    c = an.consistencia
    perdas = c[(c["Estado"] == "padrao") & (c["dif_med_s"] > 0)].sort_values("dif_med_s", ascending=False)
    assert list(an.prioridades["Curva"]) == list(perdas["Curva"])


def test_na_melhor_volta_as_barras_somam_a_diferenca_total(sessao):
    """O número grande do topo é a soma das barras e é a diferença entre os tempos oficiais."""
    nome, an, ref, comp = sessao
    v = vistas.valores_curvas(an, ref, comp, "melhor")
    tempos = an.laps[an.laps["Valida"].astype(bool)].groupby("Driver")["LapTime"].min()
    assert v["valor"].sum() == pytest.approx(tempos[comp] - tempos[ref], abs=2e-3)
    assert app.diferenca_total(an, {"ref": ref, "comp": comp}, "melhor")[0] == pytest.approx(tempos[comp] - tempos[ref], abs=2e-3)

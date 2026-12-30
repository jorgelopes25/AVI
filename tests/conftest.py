"""Fixtures partilhadas: uma análise por sessão, carregada uma vez por execução do pytest."""
import os
import sys

import pytest

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, RAIZ)

import config  # noqa: E402
import analise  # noqa: E402
from formato_dados import carregar, existe  # noqa: E402

PARES = {"qualificacao": ("VER", "LEC"), "corrida": ("GAS", "ANT"), "circuito_rapido": ("GAS", "LEC")}
# nome -> (pasta em cache/tabelas, tipo de sessão, ref, comp)
SESSOES = {n: (pasta, ses, *PARES[n]) for n, (pasta, _, _, ses) in config.SESSOES_TESTE.items()}
SESSOES.update({
    "monza24_q": ("2024_Italian_Grand_Prix_Q", "Q", "NOR", "PIA"),
    "monza24_r": ("2024_Italian_Grand_Prix_R", "R", "NOR", "LEC"),
    "ilustrativo_q": ("ILUSTRATIVO_Q", "Q", "PLA", "PLB"),   # nenhum dos dois é o mais rápido da sessão
    "ilustrativo_r": ("ILUSTRATIVO_R", "R", "PLA", "PLB"),
})


@pytest.fixture(scope="session", params=list(SESSOES))
def sessao(request):
    """Devolve (nome, Analise, ref, comp) para cada sessão que esteja na cache local."""
    pasta, tipo, ref, comp = SESSOES[request.param]
    caminho = os.path.join(RAIZ, "cache", "tabelas", pasta)
    if not existe(caminho, "laps"):
        pytest.skip(f"sessão {pasta} não está em cache/")
    an = analise.aplicar_validade(carregar(caminho), tipo)
    return request.param, analise.analisar(an, ref, comp, analise.Filtros()), ref, comp

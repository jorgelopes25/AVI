"""Fixtures partilhadas: uma análise por sessão de teste, carregada uma vez por sessão do pytest."""
import os
import sys

import pytest

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, RAIZ)

import config  # noqa: E402
import analise  # noqa: E402

PARES = {"qualificacao": ("VER", "LEC"), "corrida": ("GAS", "ANT"), "circuito_rapido": ("GAS", "LEC")}


@pytest.fixture(scope="session", params=list(config.SESSOES_TESTE))
def sessao(request):
    """Devolve (nome, Analise) para cada sessão de teste, com a cache local."""
    nome = request.param
    pasta, ano, gp, ses = config.SESSOES_TESTE[nome]
    if not os.path.exists(os.path.join(RAIZ, "cache", "tabelas", pasta, "laps.parquet")):
        pytest.skip(f"sessão {pasta} não está em cache/")
    ref, comp = PARES[nome]
    an = analise.carregar_sessao(ano, gp, ses, ref, comp)
    return nome, an, ref, comp

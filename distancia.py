"""Distância ao longo da pista a partir das coordenadas de posição (pos_data).

Em vez de integrar a velocidade (que deriva de volta para volta, ver plans/…, D3), projeta-se
cada amostra de posição sobre uma linha de referência: a trajetória da volta válida mais rápida
da sessão. A distância é o comprimento de arco dessa linha até ao ponto projetado.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

PASSO_REF_M = 1.0   # espaçamento da linha de referência densa (m)


def _xy_m(df: pd.DataFrame) -> np.ndarray:
    """Coordenadas em metros. A API devolve X, Y em décimos de metro."""
    return df[["X", "Y"]].to_numpy(float) / 10.0


def linha_referencia(pos_volta: pd.DataFrame) -> tuple[cKDTree, np.ndarray, float]:
    """Constrói a linha de referência a partir das amostras de uma volta.

    pos_volta: amostras (X, Y) ordenadas no tempo, desde a linha de partida até à chegada.
    Devolve (árvore de pesquisa, comprimento de arco de cada ponto denso, comprimento total).
    """
    xy = _xy_m(pos_volta)
    seg = np.hypot(*np.diff(xy, axis=0).T)
    s_amostra = np.concatenate(([0.0], np.cumsum(seg)))
    L = float(s_amostra[-1])
    s_denso = np.arange(0.0, L, PASSO_REF_M)
    x = np.interp(s_denso, s_amostra, xy[:, 0])
    y = np.interp(s_denso, s_amostra, xy[:, 1])
    pontos = np.column_stack([x, y])
    return cKDTree(pontos), s_denso, L


def distancia_de_amostras(xy: np.ndarray, arvore: cKDTree, s_denso: np.ndarray, L: float) -> np.ndarray:
    """Distância acumulada (m) ao longo de uma sequência de posições, começando em 0.

    Cada posição é projetada no ponto mais próximo da linha de referência. Os saltos são
    contados pelo caminho mais curto na circular (a linha fecha-se na partida/chegada).
    """
    if len(xy) == 0:
        return np.zeros(0)
    _, idx = arvore.query(xy)
    s = s_denso[idx]
    passos = np.diff(s)
    passos = (passos + L / 2) % L - L / 2          # menor diferença na circular
    return np.concatenate(([0.0], np.cumsum(passos)))

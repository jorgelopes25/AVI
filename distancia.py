"""Distância ao longo da pista a partir da posição (pos_data) e da velocidade (car_data).

Cada amostra de posição é projetada sobre uma linha de referência: a trajetória da volta válida mais
rápida da sessão. A distância é o comprimento de arco dessa linha até ao ponto projetado (plans/…, D4).
Só a posição dava cerca de 0,05 s de erro em cada ponto; junta com a velocidade dá cerca de 0,02 s.
"""
from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

import config

PASSO_REF_M = 1.0   # espaçamento da linha de referência densa (m)
PASSO_T_S = 0.05    # passo de tempo do cálculo da distância (s)
SALTO_M = 25.0      # diferença entre posição e velocidade que só se explica por um erro de projeção (m)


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


def projetar(xy: np.ndarray, referencia: tuple[cKDTree, np.ndarray, float]) -> np.ndarray:
    """Distância (m) de cada posição ao longo da linha de referência, seguida de volta para volta.

    Cada posição é projetada no ponto mais próximo da linha. Os saltos são contados pelo caminho mais curto na
    circular (a linha fecha-se na meta), por isso a distância continua a crescer quando se passa a meta.
    """
    arvore, s_denso, L = referencia
    s = s_denso[arvore.query(xy)[1]]
    passos = (np.diff(s) + L / 2) % L - L / 2
    return s[0] + np.concatenate(([0.0], np.cumsum(passos)))


def volta_na_pista(t_pos: np.ndarray, xy: np.ndarray, t_car: np.ndarray, v_ms: np.ndarray, ini: float, fim: float,
                   referencia: tuple[cKDTree, np.ndarray, float]) -> Optional[tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """Distância em cada instante de uma volta, juntando a posição e a velocidade.

    A posição não deriva, mas cada amostra tem alguns metros de ruído. A velocidade integrada é precisa de uma amostra
    para a seguinte, mas deriva ao longo da volta. Soma-se à velocidade integrada a diferença entre as duas, alisada em
    ALISAMENTO_S: fica a precisão de uma sem a deriva da outra.

    O relógio da telemetria e o do cronómetro diferem alguns centésimos, em cada volta de forma diferente. Por isso a
    telemetria é esticada para passar na meta exatamente em ini e em fim, os instantes oficiais.

    t_pos, t_car, ini, fim: tempo de sessão (s); xy: posições (m); v_ms: velocidade (m/s).
    Devolve (t, t_tel, d): instantes da volta, instantes correspondentes na telemetria e distância desde a meta (m);
    None se não houver amostras na volta. Medições em docs/calibracao.md.
    """
    L = referencia[2]
    folga = 2 * config.ALISAMENTO_S                     # além da volta, para o alisamento não ter bordas dentro dela
    jp = (t_pos >= ini - folga) & (t_pos <= fim + folga)
    jc = (t_car >= ini - folga) & (t_car <= fim + folga)
    if min(((t_pos >= ini) & (t_pos <= fim)).sum(), ((t_car >= ini) & (t_car <= fim)).sum()) < 2:
        return None
    t_pos, s = t_pos[jp], projetar(xy[jp], referencia)
    s = s - L * np.round(np.interp(ini, t_pos, s) / L)  # zero na meta desta volta

    tu = np.arange(max(t_pos[0], t_car[jc][0]), min(t_pos[-1], t_car[jc][-1]), PASSO_T_S)
    v = np.interp(tu, t_car[jc], v_ms[jc])
    andado = np.concatenate(([0.0], np.cumsum((v[1:] + v[:-1]) / 2 * PASSO_T_S)))
    dif = pd.Series(s - np.interp(t_pos, tu, andado))
    # uma posição projetada no sítio errado (pista que se cruza, como Suzuka) não pode contaminar as vizinhas
    vizinhas = dif.rolling(9, center=True, min_periods=1).median()
    dif = dif.where((dif - vizinhas).abs() < SALTO_M, vizinhas).to_numpy()
    n = int(config.ALISAMENTO_S / PASSO_T_S)
    peso = 1 - np.abs(np.arange(-n, n + 1)) / (n + 1)
    alisada = np.convolve(np.interp(tu, t_pos, dif), peso, "same") / np.convolve(np.ones(tu.size), peso, "same")
    d = np.maximum.accumulate(andado + alisada)

    meta = [np.clip(np.interp(x, d, tu), t0 - 1, t0 + 1) for x, t0 in ((0.0, ini), (L, fim))]
    t = np.append(np.arange(ini, fim, PASSO_T_S), fim)
    t_tel = np.interp(t, [ini, fim], meta)
    dist = np.interp(t_tel, tu, d)
    return t, t_tel, dist - dist[0]

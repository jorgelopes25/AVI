"""Gera duas sessões ILUSTRATIVAS (pilotos e circuito inventados) no formato bruto do FastF1.

Servem para testar o tratamento e a app sem login F1 TV. Não descrevem pilotos reais.
Uso:  python ferramentas/gerar_ilustrativo.py   ->  cache/tabelas/ILUSTRATIVO_Q e ILUSTRATIVO_R
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy.interpolate import splev, splprep

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, RAIZ)

from formato_dados import guardar  # noqa: E402

DT = 0.24          # s entre amostras, como na API
A_LAT, A_TRAV = 28.0, 38.0   # m/s²

# pontos de controlo do circuito inventado (m)
PONTOS = np.array([(0, 0), (450, 0), (850, 20), (980, 190), (800, 300), (700, 440), (860, 590), (1130, 640),
                   (1210, 850), (1010, 960), (700, 900), (480, 980), (260, 900), (300, 660), (180, 480),
                   (-90, 440), (-260, 280), (-210, 70)], float)

# por piloto: velocidade em curva, por fração da volta (centro, largura, fator), e atraso do acelerador (m)
PILOTOS = {
    "PLA": ("Equipa 1", 1.000, [], 0),
    "PLB": ("Equipa 1", 0.998, [(0.29, 0.04, 0.92), (0.58, 0.04, 0.92), (0.92, 0.04, 1.06)], 10),
    "PLC": ("Equipa 2", 1.015, [], 0),      # o mais rápido da sessão, para testar pares sem ele
    "PLD": ("Equipa 2", 1.000, [(0.42, 0.05, 0.93)], 5),
}


def circuito() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Posições de metro a metro e velocidade máxima em curva (m/s)."""
    p = np.vstack([PONTOS, PONTOS[:1]])
    tck, _ = splprep(p.T, s=0, per=True)
    u = np.linspace(0, 1, 40001)
    x, y = splev(u, tck)
    s = np.concatenate(([0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))))
    grelha = np.arange(0, s[-1], 1.0)
    ug = np.interp(grelha, s, u)
    x, y = splev(ug, tck)
    dx, dy = splev(ug, tck, der=1)
    ddx, ddy = splev(ug, tck, der=2)
    k = np.abs(dx * ddy - dy * ddx) / (dx**2 + dy**2) ** 1.5
    return np.column_stack([x, y]), grelha / grelha[-1], np.minimum(np.sqrt(A_LAT / np.maximum(k, 1e-5)), 92.0)


def simular_volta(vmax: np.ndarray, atraso_m: int):
    """Velocidade, travão e acelerador de metro a metro (duas passagens: travagem e aceleração)."""
    n = len(vmax)
    v = np.tile(vmax, 3)
    for i in range(len(v) - 2, -1, -1):
        v[i] = min(v[i], np.sqrt(v[i + 1] ** 2 + 2 * A_TRAV))
    antes = v.copy()
    desde_apex = 10**6
    for i in range(1, len(v)):
        ac = 13.0 * (1 - (v[i - 1] / 97.0) ** 2)
        desde_apex = 0 if antes[i] < antes[i - 1] else desde_apex + 1
        if desde_apex < atraso_m:
            ac *= 0.3
        v[i] = min(antes[i], np.sqrt(v[i - 1] ** 2 + 2 * ac))
    dv = np.gradient(v**2 / 2)
    m = slice(n, 2 * n)
    trav = dv[m] < -12
    acel = np.where(trav, 0, np.clip(40 + dv[m] * 25, 0, 100))
    acel = np.where(v[m] > 88, 100, acel)
    return v[m], trav, acel


def sessao(tipo: str, semente: int) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(semente)
    xy, frac, vmax = circuito()
    n = len(xy)
    laps, cars, poss = [], [], []
    n_voltas = 9 if tipo == "Q" else 26
    for i, (drv, (equipa, base, zonas, atraso)) in enumerate(PILOTOS.items()):
        t0 = 100.0 + 7.3 * i
        ts, vs, trs, acs = [], [], [], []
        for volta in range(1, n_voltas + 1):
            fator = np.full(n, base)
            for c, w, f in zonas:
                fator *= 1 + (f - 1) * np.exp(-(((frac - c) / w) ** 2))
            ruido = np.interp(frac, np.linspace(0, 1, 13), rng.normal(0, 0.008, 13))
            desgaste = 0 if tipo == "Q" else 0.0007 * ((volta - 1) % 13)
            lenta = tipo == "Q" and volta in (1, 5, 9)
            v, trav, acel = simular_volta(vmax * fator * (1 + ruido - desgaste) * (0.75 if lenta else 1), atraso)
            t = t0 + np.concatenate(([0], np.cumsum(1 / v)))
            s1, s2 = t[n // 3], t[2 * n // 3]
            pit_in = lenta and volta != 1 or (tipo == "R" and volta == 13)
            pit_out = lenta or (tipo == "R" and volta == 14)
            laps.append({
                "Driver": drv, "Team": equipa, "LapNumber": float(volta), "LapStartTime": t0, "Time": t[-1],
                "LapTime": t[-1] - t0, "Sector1Time": s1 - t0, "Sector2Time": s2 - s1, "Sector3Time": t[-1] - s2,
                "Sector1SessionTime": s1, "Sector2SessionTime": s2, "Sector3SessionTime": t[-1],
                "PitInTime": t[-1] if pit_in else np.nan, "PitOutTime": t0 if pit_out else np.nan,
                "Compound": "SOFT" if tipo == "Q" else ("MEDIUM" if volta <= 13 else "HARD"),
                "TyreLife": float(volta if volta <= 13 else volta - 13), "Deleted": False,
                "FastF1Generated": False, "IsAccurate": True, "TrackStatus": "1"})
            ts.append(t[:-1]); vs.append(v); trs.append(trav); acs.append(acel)
            t0 = t[-1]
        t, v = np.concatenate(ts), np.concatenate(vs)
        trav, acel = np.concatenate(trs), np.concatenate(acs)
        s = np.arange(len(t))
        tc = np.arange(t[0] - 1 + rng.uniform(0, DT), t[-1] + 1, DT)
        j = np.clip(np.searchsorted(t, tc), 0, len(t) - 1)
        kmh = np.interp(tc, t, v) * 3.6
        cars.append(pd.DataFrame({
            "Driver": drv, "SessionTime": tc, "Speed": np.round(kmh),
            "nGear": np.clip(np.digitize(kmh, [95, 130, 165, 200, 235, 270, 300]) + 1, 1, 8),
            "Throttle": np.round(acel[j]), "Brake": trav[j], "RPM": 9000.0 + 10 * kmh, "DRS": 0}))
        tp = tc + 0.11
        sp = np.interp(tp, t, s) % n
        ang = np.arange(n)
        poss.append(pd.DataFrame({"Driver": drv, "SessionTime": tp,
                                  "X": np.interp(sp, ang, xy[:, 0]) * 10, "Y": np.interp(sp, ang, xy[:, 1]) * 10}))
    return {"laps": pd.DataFrame(laps), "car_data": pd.concat(cars, ignore_index=True),
            "pos_data": pd.concat(poss, ignore_index=True)}


def main() -> None:
    for tipo, semente in (("Q", 7), ("R", 11)):
        pasta = os.path.join(RAIZ, "cache", "tabelas", f"ILUSTRATIVO_{tipo}")
        for nome, df in sessao(tipo, semente).items():
            guardar(df, pasta, nome)
        print("gerada", pasta)


if __name__ == "__main__":
    sys.exit(main())

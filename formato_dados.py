"""Formato de dados do protótipo AVI: esquema, carregamento, alinhamento e validação.

Camadas (ver docs/formato_dados.md):
  bruta      cache/tabelas/<sessão>/*.parquet   tal como a API devolve (tempos em segundos)
  alinhada   gerada por alinhar()               amostras por volta numa grelha regular de distância
  derivada   fases, prioridades                 ainda não geradas (tarefas do m3)

Uso (teste):  python formato_dados.py cache/tabelas/2026_Monaco_Q
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd

# tipo, unidade, descrição
ESQUEMA = {
    "laps": {
        "Driver": ("str", "-", "código de 3 letras do piloto"),
        "LapNumber": ("float", "-", "número da volta"),
        "LapStartTime": ("float", "s", "início da volta, tempo de sessão"),
        "Time": ("float", "s", "fim da volta, tempo de sessão"),
        "LapTime": ("float", "s", "tempo da volta; nulo se a volta não foi cronometrada"),
        "Compound": ("str", "-", "composto do pneu"),
        "TyreLife": ("float", "voltas", "idade do pneu"),
        "Valida": ("bool", "-", "volta válida segundo a secção 5.3 do m2"),
    },
    "car": {
        "Driver": ("str", "-", "piloto"),
        "SessionTime": ("float", "s", "tempo de sessão"),
        "Speed": ("float", "km/h", "velocidade"),
        "nGear": ("int", "-", "mudança; 0 a 8 nos dados observados"),
        "Throttle": ("float", "%", "acelerador; 100 = pedal a fundo, a API reporta até 104"),
        "Brake": ("bool", "-", "travão ligado (binário)"),
        "RPM": ("float", "rpm", "rotações"),
    },
    "alinhada": {
        "Driver": ("str", "-", "piloto"),
        "LapNumber": ("float", "-", "volta"),
        "dist_m": ("float", "m", "distância desde o início da volta, grelha regular"),
        "t_s": ("float", "s", "tempo desde o início da volta"),
        "Speed": ("float", "km/h", "velocidade interpolada"),
        "nGear": ("int", "-", "mudança da amostra mais próxima"),
        "Throttle": ("float", "%", "acelerador limitado a 0-100"),
        "Brake": ("bool", "-", "travão da amostra mais próxima"),
    },
    "curvas": {
        "Number": ("int", "-", "número da curva"),
        "Letter": ("str", "-", "letra de curva (ex.: a, b) se existir"),
        "Angle": ("float", "graus", "ângulo da curva"),
        "Distance": ("float", "m", "distância da curva ao início da volta de referência"),
    },
    "fases": {
        "Driver": ("str", "-", "piloto"),
        "LapNumber": ("float", "-", "volta"),
        "Curva": ("int", "-", "número da curva"),
        "t_aprox": ("float", "s", "tempo na aproximação (antes da travagem)"),
        "t_trav": ("float", "s", "tempo na travagem (início da travagem até ao apex)"),
        "t_saida": ("float", "s", "tempo na saída (apex até acelerador sustentado a 98%)"),
        "t_resto": ("float", "s", "tempo da reta seguinte até ao segmento seguinte"),
        "t_seg": ("float", "s", "tempo total do segmento"),
    },
    "prioridades": {
        "Curva": ("int", "-", "número da curva"),
        "Acao": ("str", "-", "ação proposta (hipótese a confirmar; ver m2 secção 6)"),
        "tempo_potencial_s": ("float", "s", "mediana do tempo perdido na curva nas voltas válidas"),
        "confianca": ("int", "voltas", "número de voltas que sustentam o padrão"),
    },
}

TOLERANCIA_FASES_S = 1e-3          # 1 ms
LIMITE_THROTTLE_API = 104          # valor máximo observado na API em 2026
TOLERANCIA_PASSO_M = 0.01


@dataclass
class Analise:
    laps: pd.DataFrame
    car: pd.DataFrame
    pos: Optional[pd.DataFrame] = None
    curvas: Optional[pd.DataFrame] = None
    alinhada: Optional[pd.DataFrame] = None
    fases: Optional[pd.DataFrame] = None
    prioridades: Optional[pd.DataFrame] = None
    diferenca: Optional[pd.DataFrame] = None
    consistencia: Optional[pd.DataFrame] = None


def _ler(pasta: str, nome: str) -> Optional[pd.DataFrame]:
    for ext, leitor in ((".parquet", pd.read_parquet), (".csv.gz", pd.read_csv)):
        c = os.path.join(pasta, nome + ext)
        if os.path.exists(c):
            return leitor(c)
    return None


def carregar(pasta: str) -> Analise:
    """Lê a camada bruta de uma sessão, por exemplo cache/tabelas/2026_Monaco_Q."""
    laps = _ler(pasta, "laps")
    car = _ler(pasta, "car_data")
    if laps is None or car is None:
        raise FileNotFoundError(f"faltam laps ou car_data em {pasta}")
    return Analise(laps=laps, car=car, pos=_ler(pasta, "pos_data"), curvas=_ler(pasta, "curvas"))


def alinhar_velocidade(an: Analise, passo_m: float = 5.0, normalizar: bool = True) -> pd.DataFrame:
    """Cria a camada alinhada: uma linha por amostra de cada volta válida, numa grelha de distância.

    A volta vai de LapStartTime a Time (fronteiras oficiais do cronómetro). As amostras de carro
    são interpoladas nessas fronteiras, por isso t_s no fim da volta é igual ao LapTime.
    A distância é a integral da velocidade no tempo (km/h / 3.6 x s). Como essa integral deriva
    de volta para volta, cada volta é escalada para o comprimento de referência (mediana das
    voltas válidas da sessão), tal como descrito na secção 5.3 do m2.
    """
    voltas = an.laps[an.laps["Valida"].astype(bool)]
    car_por_piloto = {p: g.sort_values("SessionTime") for p, g in an.car.groupby("Driver")}
    brutos = {}
    for _, v in voltas.iterrows():
        c = car_por_piloto.get(v["Driver"])
        if c is None:
            continue
        ini, fim_v = float(v["LapStartTime"]), float(v["Time"])
        st = c["SessionTime"].to_numpy(float)
        janela = (st >= ini) & (st <= fim_v)
        if janela.sum() < 2:
            continue
        s_in = st[janela]
        # fronteiras oficiais: interpola-se a velocidade nelas
        t = np.concatenate(([ini], s_in, [fim_v]))
        spd = np.interp(t, st, c["Speed"].to_numpy(float))
        thr = np.interp(t, st, c["Throttle"].to_numpy(float))
        dt = np.diff(t, prepend=t[0])
        d = np.cumsum(spd / 3.6 * dt)
        d = d - d[0]
        if d[-1] <= 0:
            continue
        # nGear e Brake: amostra mais próxima (valores discretos), sem interpolar
        nearest = np.clip(np.searchsorted(st, t), 0, len(st) - 1)
        brutos[(v["Driver"], float(v["LapNumber"]))] = {
            "t": t - ini, "d": d, "spd": spd, "thr": thr,
            "gear": c["nGear"].to_numpy()[nearest], "brk": c["Brake"].to_numpy(bool)[nearest],
        }
    colunas = list(ESQUEMA["alinhada"])
    if not brutos:
        return pd.DataFrame(columns=colunas)

    comprimento_ref = float(np.median([b["d"][-1] for b in brutos.values()]))
    partes = []
    for (drv, num), b in brutos.items():
        d = b["d"] * (comprimento_ref / b["d"][-1]) if normalizar else b["d"]
        # grelha regular + o fim exato da volta, para que a última linha seja a linha de chegada
        grade = np.append(np.arange(0.0, d[-1], passo_m), d[-1])
        idx = np.clip(np.searchsorted(d, grade), 0, len(d) - 1)
        partes.append(pd.DataFrame({
            "Driver": drv,
            "LapNumber": num,
            "dist_m": grade,
            "t_s": np.interp(grade, d, b["t"]),
            "Speed": np.interp(grade, d, b["spd"]),
            "nGear": b["gear"][idx].astype(int),
            "Throttle": np.clip(np.interp(grade, d, b["thr"]), 0, 100),
            "Brake": b["brk"][idx],
        }))
    return pd.concat(partes, ignore_index=True)[colunas]


def referencia_sessao(an: Analise):
    """Linha de referência da sessão: a volta válida mais rápida de TODOS os pilotos.

    Calcula-se sempre sobre a sessão completa, para que a distância de um par de pilotos
    seja a mesma que a de qualquer outro par (ver plans/…, D4).
    """
    from distancia import linha_referencia

    if an.pos is None:
        raise ValueError("a linha de referência precisa de pos_data")
    voltas = an.laps[an.laps["Valida"].astype(bool)].dropna(subset=["LapTime"])
    if voltas.empty:
        raise ValueError("sem voltas válidas para definir a referência")
    mais_rapida = voltas.loc[voltas["LapTime"].idxmin()]
    pr = an.pos[an.pos["Driver"] == mais_rapida["Driver"]].sort_values("SessionTime")
    jan = (pr["SessionTime"] >= mais_rapida["LapStartTime"]) & (pr["SessionTime"] <= mais_rapida["Time"])
    return linha_referencia(pr[jan])


def alinhar(an: Analise, passo_m: float = 5.0, normalizar: bool = False, fonte: str = "posicao",
            referencia=None) -> pd.DataFrame:
    """Camada alinhada. fonte='posicao' (por omissão) projeta as coordenadas numa linha de referência;
    fonte='velocidade' integra a velocidade (deriva, ver plans/carregar-sessao-analise-fastf1.md, D3).
    referencia: resultado de referencia_sessao(sessão completa). Se None, calcula-se a partir de an."""
    if fonte == "velocidade":
        return alinhar_velocidade(an, passo_m, normalizar)
    if fonte != "posicao":
        raise ValueError(f"fonte desconhecida: {fonte}")
    if an.pos is None:
        raise ValueError("camada por posição precisa de pos_data na pasta da sessão")
    from distancia import distancia_de_amostras

    voltas = an.laps[an.laps["Valida"].astype(bool)].dropna(subset=["LapTime"])
    if voltas.empty:
        return pd.DataFrame(columns=list(ESQUEMA["alinhada"]))
    arvore, s_denso, L_ref_pista = referencia if referencia is not None else referencia_sessao(an)
    pos_por = {p: g.sort_values("SessionTime") for p, g in an.pos.groupby("Driver")}
    car_por = {p: g.sort_values("SessionTime") for p, g in an.car.groupby("Driver")}

    brutos = {}
    for _, v in voltas.iterrows():
        pq, cq = pos_por.get(v["Driver"]), car_por.get(v["Driver"])
        if pq is None or cq is None:
            continue
        ini, fim_v = float(v["LapStartTime"]), float(v["Time"])
        pt = pq["SessionTime"].to_numpy(float)
        jp = (pt >= ini) & (pt <= fim_v)
        if jp.sum() < 2:
            continue
        X, Y = pq["X"].to_numpy(float), pq["Y"].to_numpy(float)
        xb = np.interp([ini, fim_v], pt, X) / 10.0
        yb = np.interp([ini, fim_v], pt, Y) / 10.0
        xy = np.vstack([[xb[0], yb[0]], np.column_stack([X[jp], Y[jp]]) / 10.0, [xb[1], yb[1]]])
        pos_t = np.concatenate(([ini], pt[jp], [fim_v]))
        d_pos = distancia_de_amostras(xy, arvore, s_denso, L_ref_pista)
        d_pos = np.maximum.accumulate(d_pos)          # ruído de projeção nunca faz a distância recuar

        ct = cq["SessionTime"].to_numpy(float)
        jc = (ct >= ini) & (ct <= fim_v)
        t = np.unique(np.concatenate((pos_t, [ini, fim_v], ct[jc])))
        t = t[(t >= ini) & (t <= fim_v)]
        d = np.interp(t, pos_t, d_pos)
        spd = np.interp(t, ct, cq["Speed"].to_numpy(float))
        thr = np.interp(t, ct, cq["Throttle"].to_numpy(float))
        near = np.clip(np.searchsorted(ct, t), 0, len(ct) - 1)
        brutos[(v["Driver"], float(v["LapNumber"]))] = {
            "t": t - ini, "d": d, "spd": spd, "thr": thr,
            "gear": cq["nGear"].to_numpy()[near], "brk": cq["Brake"].to_numpy(bool)[near],
        }

    colunas = list(ESQUEMA["alinhada"])
    if not brutos:
        return pd.DataFrame(columns=colunas)
    comprimento_ref = float(np.median([b["d"][-1] for b in brutos.values()]))
    partes = []
    for (drv, num), b in brutos.items():
        d = b["d"] * (comprimento_ref / b["d"][-1]) if normalizar and b["d"][-1] > 0 else b["d"]
        if d[-1] <= 0:
            continue
        grade = np.append(np.arange(0.0, d[-1], passo_m), d[-1])
        idx = np.clip(np.searchsorted(d, grade), 0, len(d) - 1)
        partes.append(pd.DataFrame({
            "Driver": drv, "LapNumber": num, "dist_m": grade,
            "t_s": np.interp(grade, d, b["t"]),
            "Speed": np.interp(grade, d, b["spd"]),
            "nGear": b["gear"][idx].astype(int),
            "Throttle": np.clip(np.interp(grade, d, b["thr"]), 0, 100),
            "Brake": b["brk"][idx],
        }))
    return pd.concat(partes, ignore_index=True)[colunas]


def _tipo_ok(serie: pd.Series, tipo: str) -> bool:
    if tipo == "float":
        return pd.api.types.is_float_dtype(serie) or pd.api.types.is_integer_dtype(serie)
    if tipo == "int":
        return pd.api.types.is_integer_dtype(serie)
    if tipo == "bool":
        return pd.api.types.is_bool_dtype(serie)
    return pd.api.types.is_string_dtype(serie) or serie.dtype == object


def validar(an: Analise) -> list[str]:
    """Devolve a lista de problemas encontrados; lista vazia = formato respeitado."""
    erros: list[str] = []
    tabelas = {"laps": an.laps, "car": an.car, "curvas": an.curvas,
               "alinhada": an.alinhada, "fases": an.fases, "prioridades": an.prioridades}

    for nome, tab in tabelas.items():
        if tab is None:
            continue
        for col, (tipo, _, _) in ESQUEMA[nome].items():
            if col not in tab.columns:
                erros.append(f"{nome}: falta a coluna {col}")
            elif not _tipo_ok(tab[col], tipo):
                erros.append(f"{nome}.{col}: tipo {tab[col].dtype}, esperado {tipo}")

    car = an.car
    if {"nGear", "Throttle"} <= set(car.columns):
        g = car["nGear"]
        fora = car.loc[(g < 0) | (g > 8), "nGear"]
        if len(fora):
            erros.append(f"car.nGear: {len(fora)} linhas fora de 0-8 "
                         f"(valores {sorted(fora.unique().tolist())[:10]}, velocidade mediana {car.loc[fora.index, 'Speed'].median():.0f} km/h)")
        acima = int((car["Throttle"] > LIMITE_THROTTLE_API).sum())
        if acima:
            erros.append(f"car.Throttle: {acima} linhas acima de {LIMITE_THROTTLE_API}")

    al = an.alinhada
    if al is not None and len(al):
        if ((al["Throttle"] < 0) | (al["Throttle"] > 100)).any():
            erros.append("alinhada.Throttle: valores fora de 0-100")
        d = al.sort_values(["Driver", "LapNumber", "dist_m"])
        saltos = d.groupby(["Driver", "LapNumber"])["dist_m"].diff().dropna()
        if (saltos < -1e-9).any():
            erros.append("alinhada.dist_m: a distância não é crescente dentro de uma volta")
        passo = saltos.median()
        if not np.isfinite(passo) or passo <= 0:
            erros.append("alinhada.dist_m: passo da grelha inválido")

    fa = an.fases
    if fa is not None and len(fa):
        soma = fa[["t_aprox", "t_trav", "t_saida", "t_resto"]].sum(axis=1)
        mau = int((np.abs(soma - fa["t_seg"]) > TOLERANCIA_FASES_S).sum())
        if mau:
            erros.append(f"fases: {mau} segmentos em que as fases não somam t_seg (tolerância 1 ms)")

    pr = an.prioridades
    if pr is not None and len(pr):
        validas = int(an.laps["Valida"].astype(bool).sum())
        if (pr["confianca"] > validas).any():
            erros.append(f"prioridades.confianca: excede as {validas} voltas válidas da sessão")
    return erros


def main(pasta: str) -> int:
    an = carregar(pasta)
    an.alinhada = alinhar(an)
    problemas = validar(an)
    print(f"{pasta}: {len(an.laps)} voltas, {int(an.laps['Valida'].astype(bool).sum())} válidas, "
          f"alinhada {len(an.alinhada)} amostras, {an.alinhada['dist_m'].max():.0f} m de grelha")
    if not problemas:
        print("validar: OK, nenhum problema")
    for p in problemas:
        print("PROBLEMA:", p)
    return 1 if problemas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "cache/tabelas/2026_Monaco_Q"))

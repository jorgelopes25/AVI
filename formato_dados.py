"""Formato de dados do protótipo AVI: esquema, carregamento, alinhamento e validação.

Camadas (ver docs/formato_dados.md):
  bruta      cache/tabelas/<sessão>/*.parquet   tal como a API devolve (tempos em segundos)
  alinhada   gerada por alinhar()               amostras por volta numa grelha regular de distância
  derivada   fases, consistencia, prioridades   geradas por analise.analisar()

Uso (teste):  python formato_dados.py                                 todas as sessões em cache
              python formato_dados.py cache/tabelas/2026_Monaco_Q    só uma
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from functools import lru_cache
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
        "t_tel": ("float", "s", "instante correspondente na telemetria, tempo de sessão"),
    },
    "curvas": {
        "Number": ("int", "-", "número da curva"),
        "Distance": ("float", "m", "início da travagem, na linha de referência da sessão"),
        "Fim": ("float", "m", "fronteira com a zona seguinte"),
    },
    "fases": {
        "Driver": ("str", "-", "piloto"),
        "LapNumber": ("float", "-", "volta"),
        "Curva": ("int", "-", "número da curva"),
        "t_aprox": ("float", "s", "tempo do início do segmento até ref começar a travar"),
        "t_trav": ("float", "s", "tempo daí até ao apex de ref"),
        "t_saida": ("float", "s", "tempo daí até ref acelerar a fundo (98 % sustentado)"),
        "t_resto": ("float", "s", "tempo daí até ao segmento seguinte"),
        "t_seg": ("float", "s", "tempo total do segmento"),
        "v_min_kmh": ("float", "km/h", "velocidade mínima no segmento (apex)"),
        "mudanca_apex": ("int", "-", "mudança no apex"),
        "trav_apex_m": ("float", "m", "distância do início da travagem ao apex; nulo sem travagem"),
        "apex_acel_m": ("float", "m", "distância do apex ao acelerador sustentado; nulo sem saída"),
        "v_trav_kmh": ("float", "km/h", "velocidade mais alta antes de travar"),
        "v_saida_kmh": ("float", "km/h", "velocidade no ponto em que ref acelera a fundo"),
    },
    "prioridades": {
        "Curva": ("int", "-", "número da curva"),
        "Fase": ("str", "-", "fase da curva a que a ação se refere (m2, V4-A); vazio se nenhuma se destacar"),
        "Acao": ("str", "-", "o que experimentar, com o valor (hipótese a confirmar; ver m2 secção 6)"),
        "tempo_potencial_s": ("float", "s", "mediana do tempo perdido na curva nas voltas comparáveis"),
        "margem_s": ("float", "s", "margem de erro dessa mediana (95 %)"),
        "confianca": ("int", "voltas", "número de voltas no mesmo sentido"),
        "n_total": ("int", "voltas", "número de voltas comparáveis"),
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
    evento: str = ""                    # ano e Grande Prémio, por exemplo "2024_Italian"
    sessao: Optional[str] = None        # "Q", "R", ... (preenchido por analise.aplicar_validade)
    tracado: Optional[pd.DataFrame] = None   # desenho do circuito: s_m, x_m, y_m
    base: Optional[object] = None       # voltas usadas na comparação (analise.Base)


def mais_proximo(xs: np.ndarray, x: np.ndarray) -> np.ndarray:
    """Índice do elemento de xs (crescente) mais próximo de cada x.

    np.searchsorted sozinho dá sempre o elemento seguinte: adiantava o travão até uma amostra.
    """
    i = np.clip(np.searchsorted(xs, x), 1, len(xs) - 1)
    return i - (x - xs[i - 1] <= xs[i] - x)


def data_sessao(pasta: str) -> str:
    """Data da primeira volta (texto ISO), lida sem carregar a tabela toda; vazio se não existir."""
    base = os.path.join(pasta, "laps")
    try:
        if os.path.exists(base + ".csv.gz"):
            d = pd.read_csv(base + ".csv.gz", usecols=["LapStartDate"], nrows=200)
        else:
            d = pd.read_parquet(base + ".parquet", columns=["LapStartDate"])
        return str(d["LapStartDate"].dropna().min())
    except (ValueError, KeyError, ImportError):     # sessão sem essa coluna (ilustrativa) ou ilegível neste computador
        return ""


def _ler(pasta: str, nome: str) -> Optional[pd.DataFrame]:
    base = os.path.join(pasta, nome)
    if os.path.exists(base + ".parquet") and (parquet_disponivel() or not os.path.exists(base + ".csv.gz")):
        return pd.read_parquet(base + ".parquet")
    if os.path.exists(base + ".csv.gz"):
        # TrackStatus é um código em texto ("1", "12"): lido como número deixava de coincidir com "1"
        return pd.read_csv(base + ".csv.gz", dtype={"TrackStatus": str}, low_memory=False)
    return None


def evento(pasta: str) -> str:
    """Ano e GP de uma sessão. Há pastas com o nome completo do GP e outras com o curto (perfil_fastf1.py):
    "2026_Monaco_Grand_Prix_R" e "2026_Monaco_Q" são ambas de "2026_Monaco"."""
    return os.path.basename(os.path.normpath(pasta)).rpartition("_")[0].removesuffix("_Grand_Prix")


def _curvas(pasta: str) -> Optional[pd.DataFrame]:
    """Curvas oficiais. Se a API não as devolveu (corrida do Mónaco de 2026), usa as de outra sessão do mesmo evento."""
    pasta = os.path.normpath(pasta)
    tabelas = os.path.dirname(pasta) or "."
    for p in [pasta, *(os.path.join(tabelas, p) for p in sorted(os.listdir(tabelas)) if evento(p) == evento(pasta))]:
        curvas = _ler(p, "curvas")
        if curvas is not None:
            return curvas
    return None


def nomes_pilotos(pasta: str) -> dict[str, str]:
    """Nome completo de cada piloto pelo código de 3 letras; vazio se a sessão não tiver resultados."""
    r = _ler(pasta, "results")
    if r is None or not {"Abbreviation", "FullName"} <= set(r.columns):
        return {}
    return r.dropna(subset=["Abbreviation", "FullName"]).set_index("Abbreviation")["FullName"].to_dict()


def existe(pasta: str, nome: str) -> bool:
    """A tabela está em cache, num formato que este computador consegue ler?"""
    base = os.path.join(pasta, nome)
    return os.path.exists(base + ".csv.gz") or (os.path.exists(base + ".parquet") and parquet_disponivel())


@lru_cache(maxsize=1)
def parquet_disponivel() -> bool:
    """O pyarrow pode estar instalado e não carregar (ex.: bloqueado por uma política do Windows)."""
    try:
        import pyarrow.parquet  # noqa: F401
        return True
    except ImportError:
        return False


def guardar(df: pd.DataFrame, pasta: str, nome: str) -> None:
    """Guarda uma tabela da camada bruta em Parquet ou, sem pyarrow, em csv.gz. Tempos em segundos."""
    df = pd.DataFrame(df).copy()
    for c in df.columns:
        if pd.api.types.is_timedelta64_dtype(df[c]):
            df[c] = df[c].dt.total_seconds()
    os.makedirs(pasta, exist_ok=True)
    if parquet_disponivel():
        df.to_parquet(os.path.join(pasta, f"{nome}.parquet"), index=False)
    else:
        df.to_csv(os.path.join(pasta, f"{nome}.csv.gz"), index=False,
                  compression={"method": "gzip", "compresslevel": 1})


def carregar(pasta: str) -> Analise:
    """Lê a camada bruta de uma sessão, por exemplo cache/tabelas/2026_Monaco_Q."""
    laps = _ler(pasta, "laps")
    car = _ler(pasta, "car_data")
    if laps is None or car is None:
        raise FileNotFoundError(f"faltam laps ou car_data em {pasta}")
    return Analise(laps=laps, car=car, pos=_ler(pasta, "pos_data"), curvas=_curvas(pasta), evento=evento(pasta))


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
            "ini": ini, "t": t - ini, "d": d, "spd": spd, "thr": thr,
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
            "t_tel": b["ini"] + np.interp(grade, d, b["t"]),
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
    ini, fim, ts = float(mais_rapida["LapStartTime"]), float(mais_rapida["Time"]), pr["SessionTime"].to_numpy(float)
    # com os pontos interpolados em ini e fim, a linha começa e acaba na meta, sem falhar a última dezena de metros
    t = np.concatenate(([ini], ts[(ts > ini) & (ts < fim)], [fim]))
    return linha_referencia(pd.DataFrame({k: np.interp(t, ts, pr[k].to_numpy(float)) for k in ("X", "Y")}))


def alinhar(an: Analise, passo_m: float = 5.0, normalizar: bool = False, fonte: str = "posicao",
            referencia=None) -> pd.DataFrame:
    """Camada alinhada: uma linha a cada passo_m metros de cada volta válida.

    fonte='posicao' (por omissão): distância pela posição e pela velocidade (distancia.volta_na_pista).
    fonte='velocidade': só a velocidade integrada (deriva, ver plans/carregar-sessao-analise-fastf1.md, D3); só
    aqui se usa normalizar.
    referencia: resultado de referencia_sessao(sessão completa). Se None, calcula-se a partir de an."""
    if fonte == "velocidade":
        return alinhar_velocidade(an, passo_m, normalizar)
    if fonte != "posicao":
        raise ValueError(f"fonte desconhecida: {fonte}")
    if an.pos is None:
        raise ValueError("camada por posição precisa de pos_data na pasta da sessão")
    from distancia import volta_na_pista

    colunas = list(ESQUEMA["alinhada"])
    voltas = an.laps[an.laps["Valida"].astype(bool)].dropna(subset=["LapTime"])
    if voltas.empty:
        return pd.DataFrame(columns=colunas)
    referencia = referencia if referencia is not None else referencia_sessao(an)
    pos_por = {p: g.sort_values("SessionTime") for p, g in an.pos.groupby("Driver")}
    car_por = {p: g.sort_values("SessionTime") for p, g in an.car.groupby("Driver")}
    partes = []
    for piloto, do_piloto in voltas.groupby("Driver", sort=False):
        if piloto not in pos_por or piloto not in car_por:
            continue
        p, c = pos_por[piloto], car_por[piloto]
        tp, xy = p["SessionTime"].to_numpy(float), p[["X", "Y"]].to_numpy(float) / 10.0
        tc, spd, thr = (c[k].to_numpy(float) for k in ("SessionTime", "Speed", "Throttle"))
        mud, trav = c["nGear"].to_numpy(), c["Brake"].to_numpy(bool)
        for v in do_piloto.itertuples():
            ini, fim = float(v.LapStartTime), float(v.Time)
            volta = volta_na_pista(tp, xy, tc, spd / 3.6, ini, fim, referencia)
            if volta is None or volta[2][-1] <= 0:
                continue
            t, t_tel, d = volta
            grade = np.append(np.arange(0.0, d[-1], passo_m), d[-1])
            tel = np.interp(grade, d, t_tel)                    # instante da telemetria em cada ponto da grelha
            perto = mais_proximo(tc, tel)                       # mudança e travão não se interpolam
            partes.append(pd.DataFrame({
                "Driver": piloto, "LapNumber": float(v.LapNumber), "dist_m": grade, "t_s": np.interp(grade, d, t - ini),
                "Speed": np.interp(tel, tc, spd), "nGear": mud[perto].astype(int),
                "Throttle": np.clip(np.interp(tel, tc, thr), 0, 100), "Brake": trav[perto], "t_tel": tel}))
    return pd.concat(partes, ignore_index=True)[colunas] if partes else pd.DataFrame(columns=colunas)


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
        if tab is None or tab.empty:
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


def main(pastas: list[str]) -> int:
    """Corre a análise dos dois pilotos mais rápidos de cada sessão e valida as tabelas todas. Devolve quantas têm problemas."""
    from analise import CACHE, Filtros, analisar, aplicar_validade

    tabelas = os.path.join(CACHE, "tabelas")
    com_problemas = 0
    for pasta in pastas or [os.path.join(tabelas, p) for p in sorted(os.listdir(tabelas))]:
        an = aplicar_validade(carregar(pasta), pasta.rpartition("_")[2])
        validas = an.laps[an.laps["Valida"]]
        ref, comp = validas.groupby("Driver")["LapTime"].min().nsmallest(2).index
        problemas = validar(analisar(an, ref, comp, Filtros()))
        print(f"{os.path.basename(pasta)}: {len(an.laps)} voltas, {len(validas)} válidas; análise de {ref} e {comp}:",
              "; ".join(problemas) or "sem problemas")
        com_problemas += bool(problemas)
    return com_problemas


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

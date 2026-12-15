"""Tratamento de uma sessão FastF1 (m2, secção 5.3). Entrada: cache/tabelas/<sessão>. Saída: Analise.

Passos implementados até agora: 4 (voltas válidas e carregamento).
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd

import config
from formato_dados import Analise, carregar

RAIZ = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(RAIZ, "cache")


def nome_pasta(ano: int, gp: str, sessao: str) -> str:
    """Mesma convenção de ferramentas/perfil_fastf1.py e descarregar_corridas.py."""
    return re.sub(r"[^A-Za-z0-9]+", "_", f"{ano}_{gp}_{sessao}").strip("_")


def motivo_exclusao(laps: pd.DataFrame, sessao: str, limiar_107: float = config.LIMIAR_107) -> pd.Series:
    """Motivo de exclusão de cada volta (texto vazio = volta válida), pela ordem das regras do m2 5.3."""
    motivo = pd.Series("", index=laps.index, dtype=object)

    def marca(texto: str, cond: pd.Series) -> None:
        cond = cond.fillna(False).astype(bool) & (motivo == "")
        motivo.loc[cond] = texto

    if "FastF1Generated" in laps:
        marca("gerada_fastf1", laps["FastF1Generated"])
    if "Deleted" in laps:
        marca("anulada", laps["Deleted"])
    marca("entrada_boxes", laps["PitInTime"].notna())
    marca("saida_boxes", laps["PitOutTime"].notna())
    if "TrackStatus" in laps:
        marca("pista_nao_verde", laps["TrackStatus"].astype(str).str.strip() != "1")
    if "IsAccurate" in laps:
        marca("nao_sincronizada", ~laps["IsAccurate"].fillna(False).astype(bool))
    marca("sem_tempo", laps["LapTime"].isna())
    if sessao.upper().startswith("Q"):
        # regra do m2: mais lenta do que 107 % da melhor volta do próprio piloto
        lt = laps["LapTime"].dt.total_seconds() if pd.api.types.is_timedelta64_dtype(laps["LapTime"]) else laps["LapTime"]
        melhor = lt.groupby(laps["Driver"]).transform("min")
        marca("acima_107pct", lt > limiar_107 * melhor)
    return motivo


def voltas_validas(laps: pd.DataFrame, sessao: str,
                   limiar_107: float = config.LIMIAR_107) -> tuple[pd.Series, dict[str, int]]:
    """Máscara booleana de voltas válidas e contagem de exclusões por motivo."""
    motivo = motivo_exclusao(laps, sessao, limiar_107)
    validas = motivo == ""
    contagens = {str(k): int(v) for k, v in motivo[motivo != ""].value_counts().items()}
    return validas, contagens


def fora_do_lugar(an: Analise, limite_m: float = config.LIMITE_SETOR_M) -> pd.Series:
    """Voltas cuja fronteira de setor (medida pela posição) está a mais de limite_m da mediana da sessão.

    As fronteiras de setor são fixas na pista; uma volta cuja fronteira está deslocada tem o
    cronómetro de setor noutro sítio e não pode ser comparada (ver plans/…, D3).
    Usa só as voltas que já passam nas regras do m2. Devolve uma Series booleana com o índice de laps.
    """
    from formato_dados import alinhar

    resultado = pd.Series(False, index=an.laps.index)
    base = an.laps[an.laps["Valida"].astype(bool)]
    from formato_dados import referencia_sessao

    al = alinhar(Analise(laps=base, car=an.car, pos=an.pos), passo_m=config.PASSO_M, fonte="posicao",
                 referencia=referencia_sessao(an))
    if al.empty:
        return resultado
    medidas = []
    for idx, r in base.dropna(subset=["Sector1SessionTime", "Sector2SessionTime"]).iterrows():
        g = al[(al["Driver"] == r["Driver"]) & (al["LapNumber"] == r["LapNumber"])].sort_values("dist_m")
        if g.empty:
            continue
        b1 = np.interp(r["Sector1SessionTime"] - r["LapStartTime"], g["t_s"], g["dist_m"])
        b2 = np.interp(r["Sector2SessionTime"] - r["LapStartTime"], g["t_s"], g["dist_m"])
        medidas.append((idx, b1, b2))
    if not medidas:
        return resultado
    m = pd.DataFrame(medidas, columns=["idx", "b1", "b2"]).set_index("idx")
    med1, med2 = m["b1"].median(), m["b2"].median()
    fora = ((m["b1"] - med1).abs() > limite_m) | ((m["b2"] - med2).abs() > limite_m)
    resultado.loc[fora[fora].index] = True
    return resultado


def aplicar_validade(an: Analise, sessao: str, limiar_107: float = config.LIMIAR_107) -> Analise:
    """Aplica as regras do m2 e a regra de fronteiras de setor; escreve Valida e Motivo em an.laps."""
    motivo = motivo_exclusao(an.laps, sessao, limiar_107)
    an.laps = an.laps.assign(Valida=(motivo == "").values, Motivo=motivo.values)
    if an.pos is not None:
        fora = fora_do_lugar(an).reindex(an.laps.index, fill_value=False).astype(bool)
        an.laps.loc[fora, "Valida"] = False
        an.laps.loc[fora & (an.laps["Motivo"] == ""), "Motivo"] = "setor_fora_do_lugar"
    return an


@dataclass
class Filtros:
    """Filtros da secção 5.5 do m2, com os valores por omissão."""
    consistencia_min: float = config.CONSISTENCIA_MIN
    limiar_107: float = config.LIMIAR_107
    composto: Optional[str] = None
    curvas: Optional[tuple[int, ...]] = None
    so_padroes: bool = True


FASES_COLUNAS = ["t_aprox", "t_trav", "t_saida", "t_resto"]


def fases_todas(an: Analise, pilotos: list[str], composto: Optional[str] = None) -> pd.DataFrame:
    """Fases de todas as voltas válidas dos pilotos indicados (passo 6, para todas as voltas)."""
    v = an.laps[an.laps["Valida"].astype(bool)]
    if composto:
        v = v[v["Compound"] == composto]
    partes = []
    for p in pilotos:
        for num in v.loc[v["Driver"] == p, "LapNumber"].unique():
            try:
                partes.append(fases_por_curva(an, p, float(num)))
            except ValueError:
                continue
    return pd.concat(partes, ignore_index=True) if partes else pd.DataFrame()


def consistencia(an: Analise, ref: str, comp: str, filtros: Filtros) -> pd.DataFrame:
    """Passo 8 (m2 5.3, critério de consistência), por curva.

    diferença de cada volta comparada = t_seg(comp) − t_seg(ref) da volta mais rápida de ref.
    padrão  = mesmo sinal em pelo menos filtros.consistencia_min das voltas,
              e |mediana| > max(variabilidade do comparado, incerteza do ponto).
    nc      = caso contrário (não conclusivo).
    """
    f = an.fases
    if f is None or f.empty:
        raise ValueError("gerar as fases antes da consistência")
    lap_ref = volta_mais_rapida(an, ref)
    fr = f[(f["Driver"] == ref) & (f["LapNumber"] == lap_ref)].set_index("Curva")
    fc = f[f["Driver"] == comp]
    linhas = []
    for k, ref_k in fr.iterrows():
        comp_k = fc[fc["Curva"] == k]
        if len(comp_k) < 1:
            continue
        dif = comp_k["t_seg"].to_numpy(float) - float(ref_k["t_seg"])
        med = float(np.median(dif))
        sinal = np.sign(dif) == np.sign(med) if med != 0 else np.zeros(len(dif), bool)
        frac = float(sinal.mean())
        var = float(comp_k["t_seg"].std(ddof=1)) if len(comp_k) > 1 else 0.0
        v_min = float(min(ref_k["v_min_kmh"], comp_k["v_min_kmh"].min()))
        incerteza = config.INCERTEZA_AMOSTRA_M / max(v_min / 3.6, 1e-6)
        padrao = frac >= filtros.consistencia_min and abs(med) > max(var, incerteza)
        linhas.append({
            "Curva": int(k), "Estado": "padrao" if padrao else "nc",
            "dif_med_s": med, "fracao_voltas": frac, "n_voltas": int(sinal.sum()),
            "variabilidade_s": var, "incerteza_s": incerteza,
        })
    return pd.DataFrame(linhas)


def gerar_prioridades(an: Analise, ref: str, comp: str, filtros: Filtros) -> pd.DataFrame:
    """Passo 9 (m2 5.4, cartões de prioridade).

    tempo_potencial_s = mediana do tempo perdido pelo comparado na curva (só para padrões de perda).
    confianca = número de voltas que sustentam o padrão.
    Acao = hipótese: rever a fase com maior diferença mediana, a confirmar no detalhe da curva.
    """
    cons = an.consistencia
    if cons is None or cons.empty:
        return pd.DataFrame(columns=["Curva", "Acao", "tempo_potencial_s", "confianca", "Estado"])
    f = an.fases
    lap_ref = volta_mais_rapida(an, ref)
    fr = f[(f["Driver"] == ref) & (f["LapNumber"] == lap_ref)].set_index("Curva")
    fc = f[f["Driver"] == comp]
    nomes = {"t_aprox": "rever a aproximação à curva", "t_trav": "rever a travagem",
             "t_saida": "rever a saída e o acelerador", "t_resto": "rever a reta seguinte"}
    linhas = []
    for _, c in cons.iterrows():
        if c["Estado"] != "padrao" or c["dif_med_s"] <= 0:
            continue
        k = c["Curva"]
        comp_k = fc[fc["Curva"] == k]
        difs = {col: float(np.median(comp_k[col] - fr.loc[k, col])) for col in FASES_COLUNAS}
        dom = max(difs, key=lambda x: abs(difs[x]))
        acao = nomes[dom] if abs(difs[dom]) > c["incerteza_s"] else "n.c."
        linhas.append({"Curva": int(k), "Acao": "hipótese: " + acao if acao != "n.c." else "n.c.",
                       "tempo_potencial_s": c["dif_med_s"], "confianca": int(c["n_voltas"]),
                       "Estado": c["Estado"]})
    out = pd.DataFrame(linhas, columns=["Curva", "Acao", "tempo_potencial_s", "confianca", "Estado"])
    return out.sort_values("tempo_potencial_s", ascending=False).reset_index(drop=True)


def analisar(an: Analise, ref: str, comp: str, filtros: Filtros) -> Analise:
    """Encadeia os passos 5 a 9 sobre uma Analise já validada (aplicar_validade)."""
    from formato_dados import referencia_sessao

    if an.pos is None:
        raise ValueError("a análise por posição precisa de pos_data")
    ref_linha = referencia_sessao(an)
    an.alinhada = alinhar_par(an, ref, comp, referencia=ref_linha)
    an.curvas = zonas_travagem(an)
    an.diferenca = diferenca_acumulada(an, ref, comp)
    an.fases = fases_todas(an, [ref, comp], filtros.composto)
    if filtros.curvas is not None:
        an.fases = an.fases[an.fases["Curva"].isin(filtros.curvas)]
    an.consistencia = consistencia(an, ref, comp, filtros)
    an.prioridades = gerar_prioridades(an, ref, comp, filtros)
    if filtros.so_padroes and not an.prioridades.empty:
        an.prioridades = an.prioridades[an.prioridades["Estado"] == "padrao"]
    return an


def carregar_sessao(ano: int, gp: str, sessao: str, ref: str, comp: str,
                    filtros: Optional[Filtros] = None) -> Analise:
    """Ponto de entrada: sessão FastF1 (cache primeiro) → Analise com todos os passos 1 a 9."""
    filtros = filtros or Filtros()
    an = carregar_fastf1(ano, gp, sessao)
    an = aplicar_validade(an, sessao)
    for p in (ref, comp):
        if not ((an.laps["Driver"] == p) & an.laps["Valida"].astype(bool)).any():
            raise ValueError(f"o piloto {p} não tem voltas válidas nesta sessão")
    return analisar(an, ref, comp, filtros)


def carregar_fastf1(ano: int, gp: str, sessao: str) -> Analise:
    """Lê a sessão da cache; se não existir, descarrega-a do FastF1 e guarda-a na cache.

    Procura primeiro o nome completo do GP ("Monaco Grand Prix") e depois o nome curto
    ("Monaco"), que é a convenção de ferramentas/perfil_fastf1.py.
    """
    candidatos = [gp, gp.replace(" Grand Prix", "")]
    for g in candidatos:
        pasta = os.path.join(CACHE, "tabelas", nome_pasta(ano, g, sessao))
        if os.path.exists(os.path.join(pasta, "laps.parquet")) and os.path.exists(os.path.join(pasta, "pos_data.parquet")):
            return carregar(pasta)
    pasta = os.path.join(CACHE, "tabelas", nome_pasta(ano, gp, sessao))
    _descarregar(ano, gp, sessao, pasta)
    return carregar(pasta)


def _descarregar(ano: int, gp: str, sessao: str, pasta: str) -> None:
    import fastf1  # import tardio: a análise offline não precisa do FastF1

    fastf1.Cache.enable_cache(os.path.join(CACHE, "fastf1"))
    s = fastf1.get_session(ano, gp, sessao)
    s.load(laps=True, telemetry=True, weather=False, messages=False)
    os.makedirs(pasta, exist_ok=True)

    def guardar(df: pd.DataFrame, nome: str) -> None:
        df = df.copy()
        for c in df.columns:
            if pd.api.types.is_timedelta64_dtype(df[c]):
                df[c] = df[c].dt.total_seconds()
        df.to_parquet(os.path.join(pasta, f"{nome}.parquet"), index=False)

    guardar(pd.DataFrame(s.laps), "laps")
    car = [pd.DataFrame(s.car_data[n]).assign(Driver=s.get_driver(n)["Abbreviation"])
           for n in s.drivers if n in s.car_data]
    guardar(pd.concat(car, ignore_index=True), "car_data")
    pos = [pd.DataFrame(s.pos_data[n]).assign(Driver=s.get_driver(n)["Abbreviation"])
           for n in s.drivers if n in s.pos_data]
    if pos:
        guardar(pd.concat(pos, ignore_index=True), "pos_data")
    if s.results is not None and len(s.results):
        guardar(pd.DataFrame(s.results), "results")
    try:
        info = s.get_circuit_info()
        if info is not None:
            guardar(pd.DataFrame(info.corners), "curvas")
    except Exception:
        pass  # sem curvas: carregar_sessao devolve curvas=None e avisa


def alinhar_par(an: Analise, ref: str, comp: str, referencia=None) -> pd.DataFrame:
    """Camada alinhada só para dois pilotos (passo 5). Reutiliza formato_dados.alinhar.
    referencia: linha da sessão completa (ver formato_dados.referencia_sessao)."""
    from formato_dados import alinhar, referencia_sessao

    pares = [ref, comp]
    sub = Analise(laps=an.laps[an.laps["Driver"].isin(pares)],
                  car=an.car[an.car["Driver"].isin(pares)],
                  pos=an.pos[an.pos["Driver"].isin(pares)] if an.pos is not None else None)
    if referencia is None and an.pos is not None:
        referencia = referencia_sessao(an)
    al = alinhar(sub, passo_m=config.PASSO_M, referencia=referencia)
    presentes = set(al["Driver"].unique()) if len(al) else set()
    em_falta = [p for p in pares if p not in presentes]
    if em_falta:
        raise ValueError(f"sem voltas válidas para: {em_falta}")
    return al


def segmentar(curvas: pd.DataFrame, dist_max: float) -> pd.DataFrame:
    """Segmentos por curva (passo 5, suposição 6 do plano).

    Fronteira entre curvas consecutivas = ponto médio entre as suas distâncias.
    O primeiro segmento começa em 0 m e o último acaba em dist_max.
    """
    d = np.sort(curvas["Distance"].to_numpy(float))
    meios = (d[:-1] + d[1:]) / 2
    bordas = np.concatenate(([0.0], meios, [dist_max]))
    return pd.DataFrame({
        "Curva": curvas.sort_values("Distance")["Number"].to_numpy(int),
        "ini_m": bordas[:-1],
        "fim_m": bordas[1:],
    })


def zonas_travagem(an: Analise, min_m: float = 20.0) -> pd.DataFrame:
    """Zonas de travagem da volta válida mais rápida (decisão D1 do plano).

    Cada zona é uma sequência de amostras com travão ligado, com pelo menos min_m metros.
    Devolve Number (1..n) e Distance (início da travagem, m, na linha de referência da sessão).
    Substitui os marcadores de curva do FastF1, que não coincidem com os apex (ver D1).
    """
    v = an.laps[an.laps["Valida"].astype(bool)].dropna(subset=["LapTime"])
    if v.empty or an.alinhada is None:
        raise ValueError("zonas de travagem precisam de voltas válidas e da camada alinhada")
    r = v.loc[v["LapTime"].idxmin()]
    g = an.alinhada[(an.alinhada["Driver"] == r["Driver"]) & (an.alinhada["LapNumber"] == r["LapNumber"])]
    g = g.sort_values("dist_m")
    b = g["Brake"].to_numpy(bool)
    d = g["dist_m"].to_numpy(float)
    inicios = []
    i = 0
    while i < len(b):
        if b[i]:
            j = i
            while j + 1 < len(b) and b[j + 1]:
                j += 1
            if d[j] - d[i] >= min_m:
                inicios.append(d[i])
            i = j + 1
        else:
            i += 1
    return pd.DataFrame({"Number": np.arange(1, len(inicios) + 1), "Distance": inicios})


def fases_por_curva(an: Analise, piloto: str, volta: float) -> pd.DataFrame:
    """Quatro fases de cada segmento de uma volta (passo 6, m2 5.3).

    Aproximação: do início do segmento até ao início da travagem.
    Travagem: do início da travagem até ao apex (velocidade mínima do segmento).
    Saída: do apex até o acelerador ficar acima de SAIDA_PCT durante DURACAO_SAIDA_S.
    Resto: da saída até ao fim do segmento.
    Sem travagem na janela: início da travagem = apex (t_trav = 0), marcado em sem_travagem.
    """
    al = an.alinhada
    v = al[(al["Driver"] == piloto) & (al["LapNumber"] == volta)].sort_values("dist_m")
    if v.empty:
        raise ValueError(f"sem camada alinhada para {piloto} volta {volta}")
    d = v["dist_m"].to_numpy(float)
    t = v["t_s"].to_numpy(float)
    spd = v["Speed"].to_numpy(float)
    brk = v["Brake"].to_numpy(bool)
    thr = v["Throttle"].to_numpy(float)
    dt_grade = float(np.median(np.diff(d))) if len(d) > 1 else config.PASSO_M
    segs = segmentar(an.curvas, float(d.max()))

    linhas = []
    for _, s in segs.iterrows():
        m = (d >= s["ini_m"]) & (d <= s["fim_m"])
        if m.sum() < 3:
            continue
        idx = np.flatnonzero(m)
        k_apex = idx[np.argmin(spd[idx])]
        d_apex = d[k_apex]

        antes = idx[idx <= k_apex]
        travao = antes[brk[antes]]
        sem_trav = travao.size == 0
        k_trav = k_apex if sem_trav else travao[0]

        n_sust = max(1, int(np.ceil(config.DURACAO_SAIDA_S / dt_grade)))
        depois = idx[idx >= k_apex]
        acima = thr[depois] >= config.SAIDA_PCT
        k_saida = None
        for j in range(len(depois) - n_sust + 1):
            if acima[j:j + n_sust].all():
                k_saida = depois[j]
                break
        sem_saida = k_saida is None
        if sem_saida:
            k_saida = idx[-1]

        k_ini, k_fim = idx[0], idx[-1]
        t_ini, t_fim = t[k_ini], t[k_fim]
        t_trav_ini, t_apex, t_saida = t[k_trav], t[k_apex], t[k_saida]
        linhas.append({
            "Driver": piloto,
            "LapNumber": volta,
            "Curva": int(s["Curva"]),
            "d_ini_m": d[k_ini], "d_trav_m": d[k_trav], "d_apex_m": d_apex,
            "d_saida_m": d[k_saida], "d_fim_m": d[k_fim],
            "t_aprox": t_trav_ini - t_ini,
            "t_trav": t_apex - t_trav_ini,
            "t_saida": t_saida - t_apex,
            "t_resto": t_fim - t_saida,
            "t_seg": t_fim - t_ini,
            "v_min_kmh": float(spd[k_apex]),
            "sem_travagem": bool(sem_trav),
            "sem_saida": bool(sem_saida),
        })
    return pd.DataFrame(linhas)


def volta_mais_rapida(an: Analise, piloto: str) -> float:
    """Número da volta válida mais rápida do piloto (LapTime em segundos ou timedelta)."""
    v = an.laps[(an.laps["Driver"] == piloto) & an.laps["Valida"].astype(bool) & an.laps["LapTime"].notna()]
    if v.empty:
        raise ValueError(f"sem voltas válidas para {piloto}")
    lt = v["LapTime"].dt.total_seconds() if pd.api.types.is_timedelta64_dtype(v["LapTime"]) else v["LapTime"]
    return float(v.loc[lt.idxmin(), "LapNumber"])


def diferenca_acumulada(an: Analise, ref: str, comp: str,
                        volta_ref: Optional[float] = None, volta_comp: Optional[float] = None) -> pd.DataFrame:
    """dif_s(d) = t_comp(d) − t_ref(d) na grelha comum (passo 7). Negativo = comparado mais rápido até ali.

    Por omissão, compara as voltas válidas mais rápidas de cada piloto.
    """
    if an.alinhada is None:
        raise ValueError("chamar alinhar_par antes de diferenca_acumulada")
    volta_ref = volta_mais_rapida(an, ref) if volta_ref is None else volta_ref
    volta_comp = volta_mais_rapida(an, comp) if volta_comp is None else volta_comp
    al = an.alinhada
    r = al[(al["Driver"] == ref) & (al["LapNumber"] == volta_ref)].sort_values("dist_m")
    c = al[(al["Driver"] == comp) & (al["LapNumber"] == volta_comp)].sort_values("dist_m")
    if r.empty or c.empty:
        raise ValueError("volta não está na camada alinhada")
    d = r["dist_m"].to_numpy(float)
    t_c = np.interp(d, c["dist_m"].to_numpy(float), c["t_s"].to_numpy(float))
    return pd.DataFrame({
        "Driver_ref": ref, "Driver_comp": comp,
        "LapNumber_ref": volta_ref, "LapNumber_comp": volta_comp,
        "dist_m": d,
        "dif_s": t_c - r["t_s"].to_numpy(float),
    })


if __name__ == "__main__":
    a = carregar_fastf1(*config.SESSOES_TESTE["qualificacao"][1:3], config.SESSOES_TESTE["qualificacao"][3])
    validas, contagens = voltas_validas(a.laps, "Q")
    print(f"{len(a.laps)} voltas, {int(validas.sum())} válidas, exclusões: {contagens}")

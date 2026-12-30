"""Tratamento de uma sessão FastF1 (m2, secção 5.3). Entrada: cache/tabelas/<sessão>. Saída: Analise.

Compara sempre dois pilotos: ref (referência) e comp (comparado). Diferença positiva = comp perde tempo.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field, replace
from typing import Optional

import numpy as np
import pandas as pd
from scipy.ndimage import gaussian_filter1d
from scipy.stats import t as t_student

import config
from formato_dados import Analise, carregar, existe, guardar

RAIZ = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(RAIZ, "cache")


def nome_pasta(ano: int, gp: str, sessao: str) -> str:
    """Mesma convenção de ferramentas/perfil_fastf1.py e descarregar_corridas.py."""
    return re.sub(r"[^A-Za-z0-9]+", "_", f"{ano}_{gp}_{sessao}").strip("_")


def motivo_exclusao(laps: pd.DataFrame, sessao: str, limiar_107: float = config.LIMIAR_107) -> pd.Series:
    """Motivo de exclusão de cada volta (texto vazio = volta válida), pela ordem das regras do m2 5.3."""
    motivo = pd.Series("", index=laps.index, dtype=object)

    def marca(texto: str, cond: pd.Series) -> None:
        cond = cond.astype("boolean").fillna(False).astype(bool) & (motivo == "")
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
    por_volta = {k: g for k, g in al.groupby(["Driver", "LapNumber"])}
    medidas = []
    for idx, r in base.dropna(subset=["Sector1SessionTime", "Sector2SessionTime"]).iterrows():
        g = por_volta.get((r["Driver"], r["LapNumber"]))
        if g is None:
            continue
        g = g.sort_values("dist_m")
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
    an.sessao = sessao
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
    excluidas: tuple[tuple[str, float], ...] = ()     # voltas tiradas à mão: (piloto, volta); piloto "*" = os dois


FASES_COLUNAS = ["t_aprox", "t_trav", "t_saida", "t_resto"]
METRICAS = ["d_trav_m", "d_apex_m", "d_saida_m", "trav_apex_m", "v_min_kmh", "mudanca_apex", "apex_acel_m",
            "v_trav_kmh", "v_saida_kmh"]
MEDIDAS = [*FASES_COLUNAS, "t_seg", *METRICAS]


def fases_todas(an: Analise, pilotos: list[str], composto: Optional[str] = None) -> pd.DataFrame:
    """Fases de todas as voltas válidas dos pilotos indicados (passo 6, para todas as voltas)."""
    v = an.laps[an.laps["Valida"].astype(bool)]
    if composto:
        v = v[v["Compound"] == composto]
    v = v[v["Driver"].isin(pilotos)]
    por_volta = {k: g for k, g in an.alinhada.groupby(["Driver", "LapNumber"])}
    partes = [fases_por_curva(an, d, float(n), por_volta[(d, n)])
              for d, n in dict.fromkeys(zip(v["Driver"], v["LapNumber"])) if (d, n) in por_volta]
    return pd.concat(partes, ignore_index=True) if partes else pd.DataFrame()


def fases_no_mesmo_troco(an: Analise, ref: str) -> pd.DataFrame:
    """Refaz os tempos por fase com fronteiras iguais para os dois pilotos: os pontos medianos de ref em cada curva.

    O m2 (5.3) usava os pontos de cada piloto e previa o custo: quem trava mais tarde tem uma aproximação mais longa e
    parece perder tempo nela. Com dados reais esse efeito é várias vezes maior do que a diferença a medir e troca a fase
    onde se perde (docs/calibracao.md). Aqui cada fase é o mesmo troço de pista para os dois, e a velocidade de saída é
    medida no mesmo sítio. Os pontos de travagem, apex e saída de cada piloto ficam como estavam.
    """
    f = an.fases.copy()
    de_ref = f[(f["Driver"] == ref) & f["LapNumber"].isin(an.base.voltas_ref)]
    pontos = de_ref.groupby("Curva")[["d_trav_m", "d_apex_m", "d_saida_m"]].median()
    por_volta = {k: g.sort_values("dist_m") for k, g in an.alinhada.groupby(["Driver", "LapNumber"])}
    for volta, linhas in f.groupby(["Driver", "LapNumber"]):
        g = por_volta[volta]
        fronteiras = np.column_stack([linhas["d_ini_m"], pontos.reindex(linhas["Curva"]), linhas["d_fim_m"]])
        fronteiras = np.clip(fronteiras, fronteiras[:, :1], fronteiras[:, -1:])
        f.loc[linhas.index, FASES_COLUNAS] = np.diff(np.interp(fronteiras, g["dist_m"], g["t_s"]), axis=1)
        f.loc[linhas.index, "v_saida_kmh"] = np.interp(fronteiras[:, 3], g["dist_m"], g["Speed"])
    return f


# ---------- que voltas se comparam ----------

@dataclass
class Base:
    """Voltas em que assenta a comparação de todas as voltas."""
    emparelhada: bool                 # corrida: a volta n de um contra a volta n do outro
    voltas_ref: list[float] = field(default_factory=list)
    voltas_comp: list[float] = field(default_factory=list)
    comuns: int = 0                   # corrida: voltas válidas para os dois, antes de olhar para os pneus
    impedimento: str = ""             # razão para nada poder ser padrão; vazio se não houver


def e_corrida(an: Analise) -> bool:
    return (an.sessao or "").upper() in ("R", "S")


def base_comparacao(an: Analise, ref: str, comp: str) -> Base:
    """Voltas a comparar.

    Corrida: só as voltas que os dois fizeram com o mesmo número, o mesmo composto e pneus de idade parecida.
    Comparar todas as voltas de um com todas as do outro confundia o piloto com o combustível: a 1.ª metade da
    corrida de um piloto contra a 2.ª metade dele próprio dava "padrões" (docs/calibracao.md).
    Qualificação: todas as voltas válidas de cada um, porque cada piloto sai quando quer.
    """
    f = an.fases
    r, c = (pd.Index(f.loc[f["Driver"] == p, "LapNumber"].unique()) for p in (ref, comp))
    if not e_corrida(an) or config.REGRA_PADRAO == "m2":
        return Base(False, list(r), list(c))
    comuns = r.intersection(c)
    if comuns.empty:
        return Base(False, list(r), list(c), impedimento="os dois pilotos não têm voltas em comum")
    iguais = comuns
    if {"Compound", "TyreLife"} <= set(an.laps.columns):
        p = an.laps.drop_duplicates(["Driver", "LapNumber"]).set_index(["Driver", "LapNumber"])[["Compound", "TyreLife"]]
        a, b = p.loc[ref].reindex(comuns), p.loc[comp].reindex(comuns)
        ok = (a["Compound"] == b["Compound"]) & ((a["TyreLife"] - b["TyreLife"]).abs() <= config.IDADE_PNEUS_MAX)
        iguais = comuns[ok.to_numpy()]
    if len(iguais) >= config.VOLTAS_MIN:
        return Base(True, list(iguais), list(iguais), len(comuns))
    motivo = "poucas voltas em comum" if len(comuns) < config.VOLTAS_MIN else "os pneus eram diferentes em quase todas as voltas"
    return Base(True, list(comuns), list(comuns), len(comuns), motivo)


# ---------- diferenças com margem de erro ----------

EP_MEDIANA = 1.2533           # erro-padrão da mediana face ao da média, com erros normais
DUAS_VOLTAS_95 = 1.96 * 2 ** 0.5   # margem (95 %) da diferença entre duas voltas, em desvios-padrão de uma


def margem_erro(dp, n, gl):
    """Margem de erro (95 %) de uma mediana. Com poucas voltas o fator t cresce: 5 voltas não valem 50."""
    with np.errstate(invalid="ignore", divide="ignore"):
        return EP_MEDIANA * t_student.ppf(0.975, np.where(np.asarray(gl) >= 1, gl, np.nan)) * dp / np.sqrt(n)


def medidas_por_volta(an: Analise, piloto: str, voltas: list[float], medidas: list[str] = MEDIDAS) -> pd.DataFrame:
    """Uma linha por volta e uma coluna por (medida, curva).

    Sem acelerador sustentado ou sem travagem não há esse ponto: nessas voltas a medida fica nula.
    """
    f = an.fases[(an.fases["Driver"] == piloto) & an.fases["LapNumber"].isin(voltas)].copy()
    f.loc[f["sem_saida"], ["d_saida_m"] if config.FRONTEIRAS_FASES == "referencia" else ["t_saida", "t_resto", "d_saida_m"]] = np.nan
    f.loc[f["sem_travagem"], ["d_trav_m"]] = np.nan
    return f.pivot(index="LapNumber", columns="Curva", values=medidas)


def diferencas_por_volta(an: Analise, ref: str, comp: str, medidas: list[str] = MEDIDAS) -> pd.DataFrame:
    """comp − ref em cada volta: contra a mesma volta de ref (corrida) ou contra a mediana de ref (qualificação)."""
    r, c = medidas_por_volta(an, ref, an.base.voltas_ref, medidas), medidas_por_volta(an, comp, an.base.voltas_comp, medidas)
    return c - r if an.base.emparelhada else c - r.median()


def comparar(an: Analise, ref: str, comp: str, medidas: list[str] = MEDIDAS, melhor: bool = False) -> pd.DataFrame:
    """Diferença mediana de cada medida em cada curva, com a margem de erro. Índice (Medida, Curva).

    ref, comp: medianas de cada piloto; dif: mediana das diferenças; n: voltas; mesmo: voltas no sentido de dif.
    melhor: só a melhor volta de cada um. A margem dos tempos é então o erro do cálculo; a das outras medidas é zero, porque
    nelas o que conta é o mínimo com significado (TECNICA).
    """
    if melhor:
        r, c = (medidas_por_volta(an, p, [volta_mais_rapida(an, p)], medidas).iloc[0] for p in (ref, comp))
        tempos = r.index.get_level_values(0).str.startswith("t_")
        return pd.DataFrame({"ref": r, "comp": c, "dif": c - r, "margem": np.where(tempos, DUAS_VOLTAS_95 * config.ERRO_TROCO_S, 0.0),
                             "n": 1, "mesmo": 1}).rename_axis(["Medida", "Curva"])
    r, c = medidas_por_volta(an, ref, an.base.voltas_ref, medidas), medidas_por_volta(an, comp, an.base.voltas_comp, medidas)
    d = c - r if an.base.emparelhada else c - r.median()
    n, dif = d.count(), d.median()
    if an.base.emparelhada:
        margem = margem_erro(d.std(ddof=1), n, n - 1)
    else:
        nr = r.count()
        margem = margem_erro(np.sqrt(r.var(ddof=1) / nr + c.var(ddof=1) / n), 1, np.minimum(nr, n) - 1)
    return pd.DataFrame({"ref": r.median(), "comp": c.median(), "dif": dif, "margem": margem, "n": n,
                         "mesmo": (np.sign(d) == np.sign(dif)).sum()}).rename_axis(["Medida", "Curva"])


def metricas_medianas(an: Analise, piloto: str) -> pd.DataFrame:
    """Mediana de cada medida por curva, nas voltas usadas na comparação (índice = Curva)."""
    voltas = an.base.voltas_ref if an.base.emparelhada else an.fases["LapNumber"].unique()
    return medidas_por_volta(an, piloto, list(voltas)).median().unstack(0)


def arredondar(x):
    """Ao inteiro, com 2,5 a dar 3 e −2,5 a dar −3 (o numpy dá 2 e −2)."""
    return np.trunc(x + np.copysign(0.5 + 1e-9, x))


def conducao(an: Analise, ref: str, comp: str, melhor: bool = False) -> dict[str, pd.DataFrame]:
    """Valores de cada piloto (índice = Curva), com trava_m e a_fundo_m contados a partir do apex de ref.

    melhor: os da melhor volta de cada um. Senão, os típicos. ref: medianas das voltas. comp: os de ref mais a diferença
    mediana, que na corrida é medida volta a volta; assim os dois valores e a diferença entre eles batem certo em todas as
    vistas. As distâncias não contam a partir do apex de cada um, porque então quem trava no mesmo sítio mas tem o apex mais
    à frente parecia travar mais cedo.
    Valores inteiros, para que a conta também dê certo no ecrã (189 menos 5 é 184). Na mudança não há medianas nem somas: é
    a mais usada por cada um.
    """
    q = comparar(an, ref, comp, METRICAS, melhor)
    r, c, d = (arredondar(q[k].unstack(0)) for k in ("ref", "comp", "dif"))
    if not melhor:
        c = (r + d).fillna(c)
    for p, m, voltas in ((ref, r, an.base.voltas_ref), (comp, c, an.base.voltas_comp)):
        voltas = [volta_mais_rapida(an, p)] if melhor else voltas
        m["mudanca_apex"] = medidas_por_volta(an, p, voltas, ["mudanca_apex"])["mudanca_apex"].mode().iloc[0]
    return {p: m.assign(trava_m=r["d_apex_m"] - m["d_trav_m"], a_fundo_m=m["d_saida_m"] - r["d_apex_m"]) for p, m in ((ref, r), (comp, c))}


COLUNAS_CONSISTENCIA = ["Curva", "Estado", "dif_med_s", "margem_s", "fracao_voltas", "n_voltas", "n_total", "Motivo_nc"]


def consistencia(an: Analise, ref: str, comp: str, filtros: Filtros) -> pd.DataFrame:
    """Passo 8 (m2 5.3, critério de consistência), por curva.

    padrão = mesmo sentido em pelo menos filtros.consistencia_min das voltas, e mediana maior do que a sua
             margem de erro e do que o erro do cálculo.
    nc     = caso contrário (não conclusivo), com o motivo em Motivo_nc.
    A margem de erro substitui a variabilidade do piloto e os 7 m entre amostras da regra do m2: essa regra era
    permissiva com poucas voltas e cega com muitas (o próprio m2 o reconhecia; medições em docs/calibracao.md).
    """
    if an.fases is None or an.fases.empty:
        raise ValueError("gerar as fases antes da consistência")
    if config.REGRA_PADRAO == "m2":
        return consistencia_m2(an, ref, comp, filtros)
    linhas = []
    for k, x in comparar(an, ref, comp, ["t_seg"]).loc["t_seg"].iterrows():
        if x["n"] == 0:
            continue
        frac = float(x["mesmo"] / x["n"])
        motivos = []
        if np.isnan(x["margem"]):
            motivos.append("há só uma volta para comparar")
        elif abs(x["dif"]) <= x["margem"]:
            motivos.append("a diferença é menor do que a margem de erro")
        elif abs(x["dif"]) <= config.PISO_DIF_S:
            motivos.append("a diferença é menor do que o erro do cálculo")
        if frac < filtros.consistencia_min:
            motivos.append("o sentido muda de volta para volta")
        if an.base.impedimento:
            motivos = [an.base.impedimento]
        linhas.append([int(k), "nc" if motivos else "padrao", float(x["dif"]), float(x["margem"]), frac,
                       int(x["mesmo"]), int(x["n"]), "; ".join(motivos)])
    return pd.DataFrame(linhas, columns=COLUNAS_CONSISTENCIA)


def consistencia_m2(an: Analise, ref: str, comp: str, filtros: Filtros) -> pd.DataFrame:
    """Regra original do m2, para comparar: |mediana| > variabilidade do comparado e > 7 m à velocidade mínima."""
    f = an.fases
    linhas = []
    for k in sorted(f["Curva"].unique()):
        r, c = (f[(f["Driver"] == p) & (f["Curva"] == k)] for p in (ref, comp))
        if r.empty or c.empty:
            continue
        dif = c["t_seg"].to_numpy(float) - float(r["t_seg"].median())
        med = float(np.median(dif))
        mesmo = int((np.sign(dif) == np.sign(med)).sum()) if med != 0 else 0
        var = float(c["t_seg"].std(ddof=1)) if len(c) > 1 else 0.0
        incerteza = config.INCERTEZA_AMOSTRA_M / max(float(min(r["v_min_kmh"].min(), c["v_min_kmh"].min())) / 3.6, 1e-6)
        motivos = []
        if len(c) < 2:
            motivos.append("há só uma volta para comparar")
        if mesmo / len(dif) < filtros.consistencia_min:
            motivos.append("o sentido muda de volta para volta")
        if abs(med) <= var:
            motivos.append("a diferença é menor do que a variação entre voltas")
        if abs(med) <= incerteza:
            motivos.append("a diferença é menor do que a incerteza da amostragem")
        linhas.append([int(k), "nc" if motivos else "padrao", med, max(var, incerteza), mesmo / len(dif), mesmo,
                       len(dif), "; ".join(motivos)])
    return pd.DataFrame(linhas, columns=COLUNAS_CONSISTENCIA)


# ---------- cartões ----------

NOMES_FASES = {"t_aprox": "Aproximação", "t_trav": "Travagem", "t_saida": "Saída", "t_resto": "Reta seguinte"}
# medida: mínimo com significado, sinal que custa tempo, fase e ação do cartão (m2, V4-A), fases em que a diferença pesa
TECNICA = {
    "d_trav_m": (config.INCERTEZA_AMOSTRA_M, -1, "Travagem", "Atrasar o início da travagem ~{} m", ("t_aprox", "t_trav")),
    "v_min_kmh": (config.DIF_KMH_MIN, -1, "Apex", "Levar mais ~{} km/h no apex", ("t_trav", "t_saida")),
    "d_saida_m": (config.INCERTEZA_AMOSTRA_M, 1, "Saída", "Voltar ao acelerador máximo ~{} m mais cedo", ("t_saida", "t_resto")),
    # estas duas são resultados do que se fez antes: só dão a ação quando nenhuma das três primeiras a dá
    "v_trav_kmh": (config.DIF_KMH_MIN, -1, "Aproximação", "Ver a velocidade em reta: menos ~{} km/h à chegada", ("t_aprox",)),
    "v_saida_kmh": (config.DIF_KMH_MIN, -1, "Saída", "Sair da curva com mais ~{} km/h", ("t_saida", "t_resto")),
}
RESULTADOS = ("v_trav_kmh", "v_saida_kmh")
SEM_METRICA = "Comparar os canais (diferença sem métrica dominante)"


def diferenca_clara(medida: str, x: pd.Series) -> bool:
    """A diferença de condução passa a margem de erro e o mínimo com significado?"""
    return bool(abs(x["dif"]) > x["margem"] and abs(x["dif"]) >= TECNICA[medida][0])


def por_extenso(nome: str) -> str:
    """"C7" -> "curva 7"; "C4-C5" -> "curvas 4-5"; "Z3" (zona sem número oficial) -> "zona 3"."""
    numeros = nome.replace("C", "").replace("Z", "")
    return f"{'zona' if nome[0] == 'Z' else 'curvas' if '-' in nome else 'curva'} {numeros}"


def recomendar(q: pd.DataFrame, curva: int, nomes: dict[int, str]) -> tuple[str, str]:
    """Fase e ação do cartão: a diferença de condução mais clara, em relação à margem de erro, entre as que custam tempo.

    Contam primeiro as que pesam na fase onde mais se perde e, entre essas, o que o piloto faz antes do que daí resulta.
    A fase é a da métrica escolhida, como no m2 (V4-A). Quem chega mais devagar à travagem por já ter saído mais devagar da
    curva anterior tem de corrigir a curva anterior.
    É uma hipótese: mostra o que acompanha a perda, não a sua causa.
    """
    fases = q.loc[[(f, curva) for f in FASES_COLUNAS]].droplevel("Curva")
    fases = fases[(fases["dif"] > fases["margem"]) & (fases["dif"] > config.PISO_DIF_S)]
    pior = fases["dif"].idxmax() if len(fases) else None
    custam = []
    for medida, (_, sentido, _, _, pesa) in TECNICA.items():
        x = q.loc[(medida, curva)]
        if diferenca_clara(medida, x) and np.sign(x["dif"]) == sentido:
            custam.append((pior is not None and pior not in pesa, medida in RESULTADOS, -abs(x["dif"]) / max(x["margem"], 1e-9), medida))
    if not custam:
        return NOMES_FASES.get(pior, ""), SEM_METRICA
    medida = min(custam)[-1]
    _, _, fase, acao, _ = TECNICA[medida]
    if medida == "v_trav_kmh":
        saidas = q.loc["v_saida_kmh"]
        antes = saidas.index[saidas.index.get_loc(curva) - 1]        # antes da primeira curva está a última da volta
        x = saidas.loc[antes]
        if x["dif"] < 0 and diferenca_clara("v_saida_kmh", x):
            return fase, f"Sair com mais ~{arredondar(-x['dif']):.0f} km/h d{'as' if '-' in nomes[antes] else 'a'} {por_extenso(nomes[antes])}"
    return fase, acao.format(f"{arredondar(abs(q.loc[(medida, curva), 'dif'])):.0f}")


def gerar_prioridades(an: Analise, ref: str, comp: str, filtros: Filtros) -> pd.DataFrame:
    """Passo 9 (m2 5.4, cartões de prioridade): os padrões em que comp perde tempo, do maior para o menor."""
    colunas = ["Curva", "Fase", "Acao", "tempo_potencial_s", "margem_s", "confianca", "n_total"]
    cons = an.consistencia
    perdas = cons[(cons["Estado"] == "padrao") & (cons["dif_med_s"] > 0)]
    if perdas.empty:
        return pd.DataFrame(columns=colunas)
    q = comparar(an, ref, comp)
    nomes = dict(zip(an.curvas["Number"].astype(int), an.curvas["Nome"]))
    linhas = [[int(c.Curva), *recomendar(q, c.Curva, nomes), c.dif_med_s, c.margem_s, int(c.n_voltas), int(c.n_total)] for c in perdas.itertuples()]
    return pd.DataFrame(linhas, columns=colunas).sort_values("tempo_potencial_s", ascending=False).reset_index(drop=True)


def repete_na_corrida(quali: Analise, corrida: Analise) -> dict[int, bool]:
    """Para cada curva da qualificação: a corrida tem um padrão no mesmo sentido? (m2 5.3)

    As zonas de cada sessão podem ter números diferentes; os números oficiais das curvas ligam umas às outras.
    """
    nomes_r, nomes_q = (dict(zip(a.curvas["Number"].astype(int), a.curvas["Nome"])) for a in (corrida, quali))
    sentido = {nomes_r[int(c.Curva)]: np.sign(c.dif_med_s) for c in corrida.consistencia.itertuples() if c.Estado == "padrao"}
    return {int(c.Curva): sentido.get(nomes_q[int(c.Curva)]) == np.sign(c.dif_med_s) for c in quali.consistencia.itertuples()}


def analisar(an: Analise, ref: str, comp: str, filtros: Filtros) -> Analise:
    """Encadeia os passos 5 a 9 sobre uma Analise já validada (aplicar_validade).

    Devolve uma Analise nova: a de entrada não é alterada, para poder ser reutilizada com outro par.
    """
    from formato_dados import alinhar, referencia_sessao

    if ref == comp:
        raise ValueError("escolhe dois pilotos diferentes")
    if an.pos is None:
        raise ValueError("a análise por posição precisa de pos_data")
    # curvas e distância definidas pela sessão completa: iguais para qualquer par e composto
    ref_linha = referencia_sessao(an)
    v = an.laps[an.laps["Valida"].astype(bool)].dropna(subset=["LapTime"])
    volta_sessao = alinhar(replace(an, laps=v.loc[[v["LapTime"].idxmin()]]), passo_m=config.PASSO_M,
                           referencia=ref_linha)
    curvas = zonas_travagem(volta_sessao)
    curvas["Nome"], curvas["Local"] = nomes_curvas(curvas, an.curvas, ref_linha, an.evento)

    laps = an.laps
    if filtros.composto:
        laps = laps.assign(Valida=laps["Valida"].astype(bool) & (laps["Compound"] == filtros.composto))
    if filtros.excluidas:
        fora = {(d, float(n)) for p, n in filtros.excluidas for d in ((ref, comp) if p == "*" else (p,))}
        laps = laps.assign(Valida=laps["Valida"].astype(bool)
                           & np.array([(d, float(n)) not in fora for d, n in zip(laps["Driver"], laps["LapNumber"])]))
    an = replace(an, laps=laps, curvas=curvas, tracado=tracado(ref_linha))
    an.alinhada = alinhar_par(an, ref, comp, referencia=ref_linha)
    an.diferenca = diferenca_acumulada(an, ref, comp)
    an.fases = fases_todas(an, [ref, comp])
    if filtros.curvas is not None:
        an.fases = an.fases[an.fases["Curva"].isin(filtros.curvas)]
    an.base = base_comparacao(an, ref, comp)
    if config.FRONTEIRAS_FASES == "referencia":
        an.fases = fases_no_mesmo_troco(an, ref)
    return classificar(an, ref, comp, filtros)


def classificar(an: Analise, ref: str, comp: str, filtros: Filtros) -> Analise:
    """Passos 8 e 9 isolados: mudar o limiar de consistência não obriga a refazer o alinhamento."""
    an = replace(an, consistencia=consistencia(an, ref, comp, filtros))
    an.prioridades = gerar_prioridades(an, ref, comp, filtros)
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
        if existe(pasta, "laps") and existe(pasta, "pos_data"):
            return carregar(pasta)
    pasta = os.path.join(CACHE, "tabelas", nome_pasta(ano, gp, sessao))
    descarregar(ano, gp, sessao, pasta)
    return carregar(pasta)


def abrir_fastf1():
    """O módulo fastf1 com a cache do projeto ligada. Import tardio: a análise offline não precisa do FastF1."""
    import fastf1

    os.makedirs(os.path.join(CACHE, "fastf1"), exist_ok=True)
    fastf1.Cache.configure(cache_dir=os.path.join(CACHE, "fastf1"))
    return fastf1


def descarregar(ano: int, gp: str | int, sessao: str, pasta: str) -> None:
    """Descarrega uma sessão e guarda-a em pasta. gp: nome ou número da prova. Único sítio que o faz para a app."""
    fastf1 = abrir_fastf1()
    s = fastf1.get_session(ano, gp, sessao)
    s.load(laps=True, telemetry=True, weather=False, messages=False)
    try:
        laps = pd.DataFrame(s.laps)
        telemetria = {nome: [pd.DataFrame(d[n]).assign(Driver=s.get_driver(n)["Abbreviation"]) for n in s.drivers if n in d]
                      for nome, d in (("car_data", s.car_data), ("pos_data", s.pos_data))}
    except fastf1.exceptions.DataNotLoadedError as e:
        raise RuntimeError("o FastF1 não devolveu dados. Se faltar o login F1 TV, corre: "
                           "python -m fastf1 auth f1tv --authenticate") from e
    if laps.empty or not all(telemetria.values()):
        raise RuntimeError("a sessão não tem voltas ou não tem telemetria")
    for nome, partes in telemetria.items():
        guardar(pd.concat(partes, ignore_index=True), pasta, nome)
    if s.results is not None and len(s.results):
        guardar(s.results, pasta, "results")
    try:
        info = s.get_circuit_info()
        if info is not None:
            guardar(info.corners, pasta, "curvas")
    except Exception:
        pass  # sem curvas oficiais: as zonas ficam sem o nome da curva
    guardar(laps, pasta, "laps")   # no fim: laps em cache significa sessão completa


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
    """Segmentos por curva (passo 5): do fim da zona anterior ao fim desta, sem buracos nem sobreposições.

    O primeiro segmento começa em 0 m e o último acaba em dist_max. trav_m = início da travagem na volta que definiu as zonas.
    """
    c = curvas.sort_values("Distance")
    bordas = np.concatenate(([0.0], c["Fim"].to_numpy(float)[:-1], [dist_max]))
    return pd.DataFrame({"Curva": c["Number"].to_numpy(int), "ini_m": bordas[:-1], "fim_m": bordas[1:],
                         "trav_m": c["Distance"].to_numpy(float)})


def _acelera_a_fundo(t: np.ndarray, thr: np.ndarray, candidatos: np.ndarray) -> Optional[int]:
    """Primeiro dos índices candidatos em que o acelerador passa SAIDA_PCT e lá fica durante DURACAO_SAIDA_S.

    A duração é medida em tempo e pode prolongar-se para lá do último candidato.
    """
    acima = thr >= config.SAIDA_PCT
    abaixo = np.append(np.flatnonzero(~acima), len(t))
    for j in candidatos[acima[candidatos]]:
        k = abaixo[np.searchsorted(abaixo, j)]          # primeiro ponto seguinte abaixo do limiar
        if k == len(t) or t[k] - t[j] >= config.DURACAO_SAIDA_S:
            return int(j)
    return None


def _travagem_principal(t: np.ndarray, spd: np.ndarray, brk: np.ndarray, idx: np.ndarray) -> Optional[int]:
    """Início da travagem que mais reduz a velocidade no segmento; None se não houver travagem.

    Toques separados por menos de PAUSA_TRAVAO_S são a mesma travagem. Escolher a maior ignora os toques isolados,
    tanto na reta como a meio de uma chicane (em Monza, C1-C2, o segundo toque passava por início da travagem).
    """
    on = idx[brk[idx]]
    if on.size == 0:
        return None
    corte = np.flatnonzero(np.diff(t[on]) > config.PAUSA_TRAVAO_S)
    ini, fim = on[np.append(0, corte + 1)], on[np.append(corte, on.size - 1)]
    return int(ini[np.argmax(spd[ini] - spd[fim])])


def zonas_travagem(volta: pd.DataFrame, min_m: float = 20.0) -> pd.DataFrame:
    """Zonas de travagem de uma volta alinhada (decisão D1 do plano): a mais rápida da sessão.

    Cada zona é uma sequência de amostras com travão ligado, com pelo menos min_m metros.
    Devolve, em metros na linha de referência da sessão:
      Number    1..n
      Distance  início da travagem
      Fim       fronteira com a zona seguinte: a meio entre o ponto em que se acelera a fundo e a travagem seguinte.
    A fronteira era o meio entre duas travagens; em curvas seguidas caía antes do fim da primeira, e o ponto mais lento do
    segmento seguinte era ainda a saída da curva anterior (Monza, C4-C5 e C6).
    Substitui os marcadores de curva do FastF1, que não coincidem com os apex (ver D1).
    """
    g = volta.sort_values("dist_m")
    d, t, spd, thr = (g[c].to_numpy(float) for c in ("dist_m", "t_s", "Speed", "Throttle"))
    b = np.flatnonzero(np.diff(np.concatenate(([0], g["Brake"].to_numpy(int), [0]))))
    inicios = [i for i, j in zip(b[::2], b[1::2] - 1) if d[j] - d[i] >= min_m]
    if not inicios:
        raise ValueError("a volta mais rápida da sessão não tem zonas de travagem")
    fins = []
    for i, seguinte in zip(inicios, inicios[1:]):
        apex = i + int(np.argmin(spd[i:seguinte]))
        saida = _acelera_a_fundo(t, thr, np.arange(apex, seguinte))
        fins.append((d[apex if saida is None else saida] + d[seguinte]) / 2)
    return pd.DataFrame({"Number": np.arange(1, len(inicios) + 1), "Distance": d[inicios], "Fim": [*fins, d[-1]]})


def nomes_curvas(zonas: pd.DataFrame, oficiais: Optional[pd.DataFrame], ref_linha, evento: str = "") -> tuple[list[str], list[str]]:
    """Número oficial e nome de cada zona: as curvas que ficam entre esta travagem e a seguinte ("C4-C5", "Roggia").

    As curvas oficiais são projetadas pelas coordenadas X, Y. Sem elas, fica o número da zona ("Z3").
    O nome vem de config.NOMES_CURVAS. São etiquetas: nenhum cálculo depende delas.
    """
    base = [f"Z{int(n)}" for n in zonas["Number"]]
    locais = [""] * len(base)
    if oficiais is None or not {"X", "Y", "Number"} <= set(oficiais.columns):
        return base, locais
    conhecidos = config.NOMES_CURVAS.get(evento.partition("_")[2], {})
    arvore, s_denso, comprimento = ref_linha
    _, idx = arvore.query(oficiais[["X", "Y"]].to_numpy(float) / 10.0)
    s = s_denso[idx]
    ini = zonas["Distance"].to_numpy(float)
    nomes = []
    for i, nome in enumerate(base):
        fim = ini[i + 1] if i + 1 < len(ini) else comprimento
        dentro = oficiais.loc[(s >= ini[i]) & (s < fim), "Number"].astype(int).tolist()
        if dentro:
            a, b = min(dentro), max(dentro)
            nome, locais[i] = f"C{a}" if a == b else f"C{a}-C{b}", conhecidos.get(a, "")
        nomes.append(nome)
    return nomes, locais


def fases_por_curva(an: Analise, piloto: str, volta: float, v: Optional[pd.DataFrame] = None) -> pd.DataFrame:
    """Quatro fases de cada segmento de uma volta (passo 6, m2 5.3).

    Aproximação: do início do segmento até ao início da travagem.
    Travagem: do início da travagem principal até ao apex (velocidade mínima depois de começar a travar).
    Saída: do apex até o acelerador ficar acima de SAIDA_PCT durante DURACAO_SAIDA_S (medido em
    tempo; a confirmação pode prolongar-se para lá do fim do segmento).
    Resto: da saída até ao fim do segmento.
    Sem travagem na janela: início da travagem = apex (t_trav = 0), marcado em sem_travagem.
    v: linhas dessa volta em an.alinhada, se já estiverem separadas (evita procurar na tabela toda).
    """
    if v is None:
        al = an.alinhada
        v = al[(al["Driver"] == piloto) & (al["LapNumber"] == volta)]
    v = v.sort_values("dist_m")
    if v.empty:
        raise ValueError(f"sem camada alinhada para {piloto} volta {volta}")
    d = v["dist_m"].to_numpy(float)
    t = v["t_s"].to_numpy(float)
    spd = v["Speed"].to_numpy(float)
    brk = v["Brake"].to_numpy(bool)
    thr = v["Throttle"].to_numpy(float)
    gear = v["nGear"].to_numpy(int)
    segs = segmentar(an.curvas, float(d.max()))

    linhas = []
    for _, s in segs.iterrows():
        m = (d >= s["ini_m"]) & (d < s["fim_m"])      # o ponto da fronteira é só do segmento seguinte
        if m.sum() < 3:
            continue
        idx = np.flatnonzero(m)
        k_trav = _travagem_principal(t, spd, brk, idx)
        sem_trav = k_trav is None
        # o apex vem depois da travagem; sem travagem, depois do sítio onde a volta que definiu as zonas travou
        curva = idx[idx >= k_trav] if not sem_trav else idx[d[idx] >= min(s["trav_m"], d[idx[-1]])]
        k_apex = curva[np.argmin(spd[curva])]
        d_apex = d[k_apex]
        if sem_trav:
            k_trav = k_apex
        k_saida = _acelera_a_fundo(t, thr, idx[idx >= k_apex])
        sem_saida = k_saida is None
        if sem_saida:
            k_saida = idx[-1]

        # o segmento acaba no ponto onde começa o seguinte: a soma dos segmentos é a volta toda
        k_ini, k_fim = idx[0], min(idx[-1] + 1, len(d) - 1)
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
            "mudanca_apex": int(gear[k_apex]),
            "trav_apex_m": np.nan if sem_trav else d_apex - d[k_trav],
            "apex_acel_m": np.nan if sem_saida else d[k_saida] - d_apex,
            "v_trav_kmh": float(spd[idx[0]:k_apex + 1].max()),      # a mais alta antes de travar: não depende de onde se trava
            "v_saida_kmh": np.nan if sem_saida else float(spd[k_saida]),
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
        "t_ref_s": r["t_s"].to_numpy(float),
        "dif_s": t_c - r["t_s"].to_numpy(float),
    })


def diferenca_mediana(an: Analise, ref: str, comp: str, desde: float = 0.0) -> pd.DataFrame:
    """Como diferenca_acumulada, mas com todas as voltas comparáveis: mediana e margem de erro em cada ponto.

    desde: ponto da pista (m) onde a diferença começa a contar; com o início de uma curva, acaba no tempo dessa curva.
    Cada volta é esticada para o mesmo comprimento, para que o último ponto seja o tempo de volta oficial.
    """
    al, b = an.alinhada, an.base
    por_volta = {k: g for k, g in al.groupby(["Driver", "LapNumber"])}
    fim = float(al.groupby(["Driver", "LapNumber"])["dist_m"].max().median())
    grelha = np.append(np.arange(0.0, fim, config.PASSO_M), fim)

    def tempos(piloto: str, voltas: list[float]) -> np.ndarray:
        out = []
        for n in voltas:
            g = por_volta[(piloto, n)].sort_values("dist_m")
            d = g["dist_m"].to_numpy(float)
            t = np.interp(grelha * d[-1] / fim, d, g["t_s"].to_numpy(float))
            out.append(t - np.interp(desde, grelha, t))
        return np.array(out)

    r, c = tempos(ref, b.voltas_ref), tempos(comp, b.voltas_comp)
    if b.emparelhada:
        d = c - r
        dif, margem = np.median(d, axis=0), margem_erro(d.std(axis=0, ddof=1), len(d), len(d) - 1)
    else:
        dif = np.median(c, axis=0) - np.median(r, axis=0)
        ep = np.sqrt(r.var(axis=0, ddof=1) / len(r) + c.var(axis=0, ddof=1) / len(c)) if min(len(r), len(c)) > 1 else np.nan
        margem = margem_erro(ep, 1, min(len(r), len(c)) - 1)
    return pd.DataFrame({"dist_m": grelha, "t_ref_s": np.median(r, axis=0), "dif_s": dif, "margem_s": margem})


def voltas_tipicas(an: Analise, ref: str, comp: str, curva: int) -> tuple[float, float]:
    """A volta de cada piloto que melhor representa a curva: a mais próxima das medianas que a tabela mostra.

    Na corrida é a mesma volta para os dois, e conta também a diferença entre eles (o tempo perdido pesa o triplo). Só com a
    diferença saíam voltas atípicas, p. ex. a 2.ª, com o depósito cheio e uma mudança abaixo do habitual nos dois.
    """
    tecnica = ["d_trav_m", "v_trav_kmh", "v_min_kmh", "mudanca_apex", "d_saida_m", "v_saida_kmh"]

    def afastamento(m: pd.DataFrame) -> pd.DataFrame:
        """Quadrado da distância à mediana, em unidades do desvio habitual de cada medida (sem medida conta como 3 desvios)."""
        d = (m - m.median()).abs()
        return (d / d.median().where(lambda e: e > 0, d.mean()).replace(0, 1).fillna(1)).fillna(3) ** 2

    r, c = (medidas_por_volta(an, p, v, ["t_seg", *tecnica]).xs(curva, axis=1, level=1)
            for p, v in ((ref, an.base.voltas_ref), (comp, an.base.voltas_comp)))
    if not an.base.emparelhada:
        return tuple(float(afastamento(m).sum(axis=1).idxmin()) for m in (r, c))
    d = afastamento(c - r)
    v = float((afastamento(r[tecnica]).sum(axis=1) + afastamento(c[tecnica]).sum(axis=1) + d.sum(axis=1) + 2 * d["t_seg"]).idxmin())
    return v, v


def tracado(ref_linha) -> pd.DataFrame:
    """Desenho do circuito a partir da linha de referência da sessão: x_m, y_m e distância s_m de cada ponto.

    Só para desenhar: alisado, porque a posição só é medida a cada 15 a 20 m, e rodado para o lado mais comprido
    ficar na horizontal e a meta em baixo.
    """
    arvore, s, _ = ref_linha
    xy = arvore.data - arvore.data.mean(axis=0)
    um = gaussian_filter1d(xy, 13, axis=0, mode="wrap")
    xy = 2 * um - gaussian_filter1d(um, 13, axis=0, mode="wrap")     # a segunda passagem devolve o que a primeira cortou nas curvas
    a, b = np.linalg.svd(xy, full_matrices=False)[2][0]      # direção em que o circuito é mais comprido
    xy = xy @ np.array([[a, -b], [b, a]])
    if xy[0, 1] > 0:
        xy = -xy
    return pd.DataFrame({"s_m": s, "x_m": xy[:, 0], "y_m": xy[:, 1]})


def amostras_reais(an: Analise, piloto: str, volta: float) -> pd.DataFrame:
    """Amostras de carro de uma volta, sem interpolação de valores, com a distância na pista.

    A camada alinhada tem um ponto a cada 5 m; a API só mede a cada ~0,24 s. As vistas de detalhe
    mostram estes pontos para que a incerteza entre amostras fique visível.
    """
    v = an.laps[(an.laps["Driver"] == piloto) & (an.laps["LapNumber"] == volta)].iloc[0]
    c = an.car[(an.car["Driver"] == piloto) & an.car["SessionTime"].between(v["LapStartTime"], v["Time"])]
    g = an.alinhada[(an.alinhada["Driver"] == piloto) & (an.alinhada["LapNumber"] == volta)].sort_values("dist_m")
    c = c.sort_values("SessionTime")
    t, d = (np.interp(c["SessionTime"], g["t_tel"], g[k]) for k in ("t_s", "dist_m"))
    return c.assign(t_s=t, dist_m=d, Throttle=c["Throttle"].clip(0, 100))


if __name__ == "__main__":
    a = carregar_fastf1(*config.SESSOES_TESTE["qualificacao"][1:3], config.SESSOES_TESTE["qualificacao"][3])
    validas, contagens = voltas_validas(a.laps, "Q")
    print(f"{len(a.laps)} voltas, {int(validas.sum())} válidas, exclusões: {contagens}")

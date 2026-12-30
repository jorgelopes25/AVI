"""Vistas V1 a V5 (m2, secção 5.4). Cada função recebe uma Analise e devolve uma figura Plotly ou os números de um desenho.

Comparam sempre dois pilotos: ref (azul, círculo) e comp (laranja, quadrado). Diferença positiva =
comp perde tempo (laranja); negativa = ganha (azul); cinzento = não conclusivo (n.c.) ou margem de erro.
est: "mediana" = todas as voltas comparáveis; "melhor" = só a melhor volta de cada um.
O circuito, as barras (V1-B) e os recortes dos cartões são desenhados no browser (assets/movimento.js e app.py) com os
números de curvas(), cena() e recorte(). Nas figuras, meta dá nome às linhas que assets/movimento.js anima.
Não há cálculo de telemetria aqui: isso é de analise.py.
"""
from __future__ import annotations

import re
from math import copysign

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

import analise
import config
from config import AREIA, AZUL, CINZENTO, GRAFITE, LARANJA
from formato_dados import Analise

FONTE = "Barlow, 'Segoe UI', Arial, sans-serif"
TITULOS = "'Barlow Condensed', Barlow, 'Segoe UI', Arial, sans-serif"
GRELHA = "#E6E4DD"
AREIA_CLARA = "#F8F7F3"
TEXTO_SEC = "#5E5C56"
AZUL_LEVE = "#8FB8E9"                      # voltas da referência, por trás das do comparado
FAIXA = "rgba(167,165,156,0.30)"           # margem de erro
PERDA, GANHO = "rgba(235,104,52,0.13)", "rgba(42,120,214,0.13)"     # área entre a linha e o zero


# ---------- texto ----------

def num(x: float, casas: int = 3, sinal: bool = False) -> str:
    """Número com vírgula decimal e sinal de menos tipográfico."""
    if x is None or pd.isna(x):
        return "–"
    x = round(float(x) + copysign(1e-9, x), casas) + 0.0       # 2,5 arredonda para 3 (o Python dá 2); + 0.0 evita "−0"
    txt = f"{x:+.{casas}f}" if sinal and x else f"{x:.{casas}f}"
    return txt.replace(".", ",").replace("-", "−")


def tempo(s: float, casas: int = 3) -> str:
    """Tempo por volta: 84.512 -> "1:24,512"."""
    s = round(s, casas)
    return f"{int(s // 60)}:{num(s % 60, casas).zfill(3 + casas if casas else 2)}"


def nomes(an: Analise) -> dict[int, str]:
    """Número oficial de cada zona: "C7", "C4-C5"."""
    return dict(zip(an.curvas["Number"].astype(int), an.curvas["Nome"]))


def locais(an: Analise) -> dict[int, str]:
    """Nome por que a curva é conhecida ("Lesmo 2"); vazio se não estiver em config.NOMES_CURVAS."""
    return dict(zip(an.curvas["Number"].astype(int), an.curvas["Local"]))


def nome_completo(an: Analise, curva: int) -> str:
    return f"{nomes(an)[curva]} {locais(an)[curva]}".strip()


def titulo(an: Analise, curva: int) -> str:
    """"Curva 7", "Curvas 4-5"."""
    return analise.por_extenso(nomes(an)[curva]).capitalize()


def cor(estado: str, dif: float) -> str:
    if estado == "nc":
        return CINZENTO
    return LARANJA if dif > 0 else AZUL


# ---------- base das figuras ----------

def _base(fig: go.Figure, **layout) -> go.Figure:
    fig.update_layout(
        template="none", separators=",.", paper_bgcolor="white", plot_bgcolor="white",
        font=dict(family=FONTE, size=15, color=GRAFITE),
        hoverlabel=dict(bgcolor="white", bordercolor=CINZENTO, font=dict(family=FONTE, color=GRAFITE, size=14)),
        margin=dict(l=52, r=20, t=30, b=46), dragmode=False, clickmode="event",
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, font=dict(size=14)),
    )
    for eixos in (fig.update_xaxes, fig.update_yaxes):
        eixos(gridcolor=GRELHA, zeroline=False, tickcolor=GRELHA, linecolor=GRELHA, title_standoff=8, title_font=dict(size=14, color=TEXTO_SEC))
    fig.update_layout(**layout)
    return fig


def _sentido(fig: go.Figure, comp: str) -> None:
    """Eixo vertical em segundos, com o sentido escrito na horizontal: um título rodado lê-se pior."""
    fig.update_yaxes(ticksuffix=" s ")
    for texto, y, lado in ((f"{comp} perde tempo", 1, "top"), (f"{comp} ganha tempo", 0, "bottom")):
        fig.add_annotation(text=texto, showarrow=False, xref="paper", x=0, xanchor="left", xshift=6, yref="paper", y=y, yanchor=lado,
                           font=dict(size=14, color=TEXTO_SEC), bgcolor="rgba(255,255,255,0.8)")


def visiveis(c: pd.DataFrame, so_padroes: bool) -> pd.DataFrame:
    return c[c["Estado"] == "padrao"] if so_padroes else c


def valores_curvas(an: Analise, ref: str, comp: str, est: str) -> pd.DataFrame:
    """Consistência de cada curva com o valor e a margem a mostrar: da mediana das voltas ou da melhor volta."""
    c = an.consistencia.copy()
    c["valor"], c["margem"] = c["dif_med_s"], c["margem_s"]
    if est == "melhor":
        c["valor"] = analise.comparar(an, ref, comp, ["t_seg"], melhor=True).loc["t_seg", "dif"].reindex(c["Curva"]).to_numpy()
        c["margem"] = np.nan
    return c


def _na_pista(tr: pd.DataFrame, s) -> tuple[np.ndarray, np.ndarray]:
    return tuple(np.interp(s, tr["s_m"], tr[e]) for e in ("x_m", "y_m"))


# ---------- palco: circuito, barras (V1-B) e recortes dos cartões (V4-A) ----------

PALCO = (380, 258, 20)                     # largura e altura máxima do desenho do circuito, e margem à volta da pista (px)
RAIO = 13                                  # raio do número de cada curva (px)


def _ate(centros: np.ndarray, meio, pontos: np.ndarray) -> np.ndarray:
    """Distância de cada retângulo (centro e metade do tamanho; 0 = só o centro) ao mais próximo dos pontos."""
    return np.hypot(*np.moveaxis(np.maximum(np.abs(centros[:, None] - pontos[None]) - meio, 0), 2, 0)).min(axis=1)


def _livres(pista: np.ndarray, apex: np.ndarray, larg: float, alt: float) -> np.ndarray:
    """Onde pôr o número de cada curva: junto ao apex, do lado mais livre, sem tapar a pista nem os outros números."""
    angulo, raio = (g.ravel() for g in np.meshgrid(np.arange(0, 2 * np.pi, np.pi / 16), (22, 27, 33, 40, 50)))
    sentido = np.column_stack([np.cos(angulo), np.sin(angulo)])
    centro, postos = pista.mean(axis=0), []
    for a in apex:
        p = a + raio[:, None] * sentido
        fora = (a - centro) / max(np.hypot(*(a - centro)), 1e-6)
        ate_pista = _ate(p, 0, pista) - RAIO - 7
        ate_numeros = _ate(p, 0, np.array(postos)) - 2 * RAIO - 4 if postos else np.zeros(len(p))
        ate_borda = np.min([p[:, 0], p[:, 1], larg - p[:, 0], alt - p[:, 1]], axis=0) - RAIO - 3
        custo = raio * 0.5 - 4 * (sentido @ fora) + 6 * np.maximum(-ate_pista, 0) + 9 * np.maximum(-ate_numeros, 0) + 20 * np.maximum(-ate_borda, 0)
        postos.append(p[np.argmin(custo)])
    return np.array(postos)


def curvas(an: Analise, ref: str, comp: str, est: str, so_padroes: bool = False) -> list[dict]:
    """O que se mostra de cada curva no circuito e nas barras, pela ordem da pista.

    lugar: posição na lista, da maior perda para o maior ganho; None se o filtro "só os padrões" a esconder.
    """
    c = valores_curvas(an, ref, comp, est)
    c["lugar"] = visiveis(c, so_padroes)["valor"].rank(ascending=False, method="first").sub(1)
    n, sitio, saida = nomes(an), locais(an), []
    for r in c.sort_values("Curva").itertuples():
        frases = [f"{comp} {'perde' if r.valor > 0 else 'ganha'} {num(abs(r.valor))} s" + ("" if pd.isna(r.margem) else f" (±{num(r.margem)})"),
                  f"{'perde' if r.dif_med_s > 0 else 'ganha'} em {r.n_voltas} de {r.n_total} voltas", *(f"n.c.: {m}" for m in r.Motivo_nc.split("; ") if m)]
        saida.append({"curva": int(r.Curva), "nome": n[r.Curva], "local": sitio[r.Curva], "valor": float(r.valor), "margem": float(r.margem),
                      "estado": "nc" if r.Estado == "nc" else "perde" if r.valor > 0 else "ganha",
                      "lugar": None if pd.isna(r.lugar) else int(r.lugar), "frases": frases})
    return saida


def cena(an: Analise, ref: str, comp: str, est: str) -> dict:
    """O circuito do palco, em píxeis do desenho: a pista, o tempo dos dois em cada ponto e o que se sabe de cada curva.

    s: distância (m); t: tempo da referência até aí (s); dif: diferença acumulada (s). Com estes três, os carros andam na
    pista ao ritmo real.
    """
    tr, (larg, alto, folga) = an.tracado, PALCO
    total = float(tr["s_m"].max())
    metros_px = max(np.ptp(tr["x_m"]) / (larg - 2 * folga), np.ptp(tr["y_m"]) / (alto - 2 * folga))
    alt = max(np.ptp(tr["y_m"]) / metros_px + 2 * folga, 150)

    def no_desenho(s) -> np.ndarray:
        x, y = _na_pista(tr, s)
        return np.column_stack([larg / 2 + (x - (tr["x_m"].max() + tr["x_m"].min()) / 2) / metros_px,
                                alt / 2 - (y - (tr["y_m"].max() + tr["y_m"].min()) / 2) / metros_px])

    s = np.linspace(0, total, int(total // 10) + 1)
    d = an.diferenca if est == "melhor" else analise.diferenca_mediana(an, ref, comp)
    t, dif = (np.interp(s, d["dist_m"] * total / d["dist_m"].iloc[-1], d[c]) for c in ("t_ref_s", "dif_s"))
    pista = no_desenho(s)
    apex = analise.metricas_medianas(an, ref)["d_apex_m"]
    seg = analise.segmentar(an.curvas, total).set_index("Curva")
    lista = [c for c in curvas(an, ref, comp, est) if c["curva"] in apex.index]
    ks = [c["curva"] for c in lista]
    no_apex = no_desenho(apex[ks])
    for c, a, p in zip(lista, no_apex, _livres(pista, no_apex, larg, alt)):
        c.update(ini=float(seg.loc[c["curva"], "ini_m"]), fim=float(seg.loc[c["curva"], "fim_m"]), apex=float(apex[c["curva"]]),
                 numero=re.search(r"[0-9]+", c["nome"]).group(), titulo=f"{titulo(an, c['curva'])} {c['local']}".strip(),
                 x=round(float(p[0]), 1), y=round(float(p[1]), 1), xa=round(float(a[0]), 1), ya=round(float(a[1]), 1))
        c["margem"] = None if np.isnan(c["margem"]) else c["margem"]         # o JSON não tem NaN
        c["janela"] = [v for k, v in recorte(an, ref, c["curva"], "").items() if k in ("ini", "fim")]
    return {"larg": larg, "alt": round(float(alt), 1), "total": total, "ref": ref, "comp": comp, "curvas": lista,
            "s": s.round(1).tolist(), "x": pista[:, 0].round(2).tolist(), "y": pista[:, 1].round(2).tolist(),
            "t": t.round(3).tolist(), "dif": dif.round(4).tolist()}


def recorte(an: Analise, ref: str, curva: int, fase: str) -> dict[str, float]:
    """O troço de pista desenhado num cartão (ini a fim, em metros) e a parte que fica a laranja (de a ate): a fase do cartão,
    ou a curva toda, se nenhuma fase se destacar."""
    m = analise.metricas_medianas(an, ref).loc[curva]
    s = analise.segmentar(an.curvas, float(an.tracado["s_m"].max())).set_index("Curva").loc[curva]
    apex = m["d_apex_m"]
    trav = m["d_trav_m"] if pd.notna(m["d_trav_m"]) else apex
    saida = m["d_saida_m"] if pd.notna(m["d_saida_m"]) else s["fim_m"]
    ini, fim = max(s["ini_m"], trav - 130), min(s["fim_m"], saida + 130)
    de, ate = {"Aproximação": (ini, trav), "Travagem": (trav, apex), "Apex": (apex - 25, apex + 25), "Saída": (apex, saida),
               "Reta seguinte": (saida, fim)}.get(fase, (ini, fim))
    return {k: round(float(v), 1) for k, v in (("ini", ini), ("fim", fim), ("de", de), ("ate", ate))}


# ---------- V1: onde ----------

def v1_delta(an: Analise, ref: str, comp: str, sel: int, est: str) -> go.Figure:
    """V1-A: diferença acumulada ao longo da volta, com a margem de erro em cada ponto."""
    if est == "melhor":
        d = an.diferenca
        x, y = d["dist_m"].to_numpy(), d["dif_s"].to_numpy()
        # no início e no fim da volta não há erro: aí a diferença é a dos tempos oficiais
        margem = analise.DUAS_VOLTAS_95 * config.ERRO_PONTO_S * np.clip(np.minimum(x, x[-1] - x) / 300, 0, 1)
    else:
        d = analise.diferenca_mediana(an, ref, comp)
        x = d["dist_m"].to_numpy()
        # média de 50 m só para o desenho: tira o serrilhado das amostras sem mexer no valor final
        y, margem = (d[c].rolling(11, center=True, min_periods=1).mean().to_numpy(copy=True) for c in ("dif_s", "margem_s"))
        y[[0, -1]], margem[-1] = d["dif_s"].iloc[[0, -1]], d["margem_s"].iloc[-1]
    seg = analise.segmentar(an.curvas, float(x.max()))
    n = nomes(an)
    curva = seg["Curva"].to_numpy()[np.clip(np.searchsorted(seg["ini_m"], x, side="right") - 1, 0, len(seg) - 1)]
    fig = go.Figure()
    s = seg.set_index("Curva").loc[sel]
    fig.add_vrect(x0=s["ini_m"], x1=s["fim_m"], fillcolor=AREIA, line_width=0, layer="below", name="faixa")
    for r in seg.itertuples():
        if r.ini_m > 0:
            fig.add_vline(x=r.ini_m, line=dict(color=GRELHA, width=1), layer="below")
        fig.add_annotation(x=(r.ini_m + r.fim_m) / 2, y=1, yref="paper", yanchor="bottom", showarrow=False,
                           text=n[r.Curva], font=dict(family=TITULOS, size=20 if r.Curva == sel else 17, weight=700 if r.Curva == sel else 600,
                                                      color=GRAFITE if r.Curva == sel else TEXTO_SEC))
    if est == "melhor":                      # com a mediana, a margem de erro já ocupa esse espaço
        for area, preenche in ((np.maximum(y, 0), PERDA), (np.minimum(y, 0), GANHO)):
            fig.add_scatter(x=x, y=area, fill="tozeroy", fillcolor=preenche, line=dict(width=0), mode="lines", hoverinfo="skip", showlegend=False)
    if not np.isnan(margem).all():
        fig.add_scatter(x=np.concatenate([x, x[::-1]]), y=np.concatenate([y + margem, (y - margem)[::-1]]), fill="toself", name="margem de erro",
                        fillcolor=FAIXA, line=dict(width=0), mode="lines", hoverinfo="skip")
    fig.add_hline(y=0, line=dict(color=AZUL, width=2, dash="dash"))
    fig.add_scatter(x=x, y=y, mode="lines", line=dict(color=LARANJA, width=4), customdata=curva, meta="delta",
                    hovertext=[f"{n[int(k)]}, {num(a, 0)} m<br><b>{num(b, 3, True)} s</b>" + ("" if np.isnan(m) else f" (±{num(m, 2)})")
                               for k, a, b, m in zip(curva, x, y, margem)],
                    hoverinfo="text", showlegend=False)
    # os dois nomes à direita, afastados se a diferença final for quase nula
    alto = max(float(np.nanmax(np.abs(y) + np.nan_to_num(margem))), 0.05)
    perto = abs(y[-1]) < 0.12 * alto
    fig.add_annotation(x=x[-1], y=y[-1], text=f"{comp} {num(y[-1], 3, True)} s", showarrow=False, font=dict(family=TITULOS, size=24, weight=800),
                       xanchor="left", xshift=9, yshift=(13 if y[-1] >= 0 else -13) if perto else 0)
    fig.add_annotation(x=x[-1], y=0, text=f"{ref} referência", showarrow=False, xanchor="left", xshift=9, font=dict(family=TITULOS, size=20, weight=600),
                       yshift=(-13 if y[-1] >= 0 else 13) if perto else 0)
    _base(fig, margin=dict(l=58, r=136, t=30, b=50), hovermode="x", legend=dict(x=1.01, xanchor="left", y=0, yanchor="top"))
    fig.update_xaxes(title_text="distância na volta (m)", showgrid=False, range=[0, x[-1]], showspikes=True, spikemode="across",
                     spikethickness=1, spikecolor=CINZENTO, spikedash="solid")
    _sentido(fig, comp)
    return fig


# ---------- V2: porquê ----------

def voltas_a_mostrar(an: Analise, ref: str, comp: str, sel: int, est: str) -> tuple[float, float]:
    """Voltas da vista de detalhe: a mais representativa da curva ou a melhor de cada um."""
    if est == "melhor":
        return analise.volta_mais_rapida(an, ref), analise.volta_mais_rapida(an, comp)
    return analise.voltas_tipicas(an, ref, comp, sel)


def _diferenca_na_curva(an: Analise, ref: str, comp: str, ini: float, est: str) -> pd.DataFrame:
    """Diferença a contar do início do segmento: acaba no valor da barra dessa curva."""
    if est != "melhor":
        return analise.diferenca_mediana(an, ref, comp, desde=ini)
    d = an.diferenca[["dist_m", "dif_s"]].copy()
    d["dif_s"] -= np.interp(ini, d["dist_m"], d["dif_s"])
    return d.assign(margem_s=np.where(d["dist_m"] > ini, analise.DUAS_VOLTAS_95 * config.ERRO_TROCO_S, 0))


def v2_canais(an: Analise, ref: str, comp: str, sel: int, est: str) -> go.Figure:
    """V2-A: a diferença a formar-se na curva (V2-C do m2) e, alinhados com ela, os canais. Os pontos são as amostras reais."""
    fig = make_subplots(rows=5, cols=1, shared_xaxes=True, vertical_spacing=0.052, row_heights=[0.2, 0.36, 0.18, 0.15, 0.11])
    seg = analise.segmentar(an.curvas, float(an.alinhada["dist_m"].max())).set_index("Curva").loc[sel]
    voltas = dict(zip((ref, comp), voltas_a_mostrar(an, ref, comp, sel, est)))
    f = an.fases[an.fases["Curva"] == sel].set_index(["Driver", "LapNumber"])
    fr, fc = f.loc[(ref, voltas[ref])], f.loc[(comp, voltas[comp])]
    ini = max(seg["ini_m"], min(fr["d_trav_m"], fc["d_trav_m"]) - 150)
    fim = min(seg["fim_m"], max(fr["d_saida_m"], fc["d_saida_m"]) + 150)
    # travagem e saída da referência em fundo; os pontos de cada piloto ficam nas linhas verticais
    for a, b, fundo, nome in ((fr["d_trav_m"], fr["d_apex_m"], AREIA, "travagem"), (fr["d_apex_m"], fr["d_saida_m"], AREIA_CLARA, "saida")):
        fig.add_vrect(x0=a, x1=b, fillcolor=fundo, line_width=0, layer="below", row="all", col=1, exclude_empty_subplots=False, name=nome)
    d = _diferenca_na_curva(an, ref, comp, seg["ini_m"], est)
    d = d[d["dist_m"].between(ini - 5, fim + 5)]
    if d["margem_s"].notna().any():
        fig.add_scatter(x=[*d["dist_m"], *d["dist_m"][::-1]], y=[*(d["dif_s"] + d["margem_s"]), *(d["dif_s"] - d["margem_s"])[::-1]], fill="toself",
                        fillcolor=FAIXA, line=dict(width=0), mode="lines", hoverinfo="skip", showlegend=False, row=1, col=1)
    fig.add_scatter(x=d["dist_m"], y=d["dif_s"], mode="lines", line=dict(color=LARANJA, width=3), showlegend=False, meta="atraso",
                    hovertext=[f"atraso de {comp}: <b>{num(v, 3, True)} s</b>" for v in d["dif_s"]], hoverinfo="text", row=1, col=1)
    fig.add_hline(y=0, line=dict(color=AZUL, width=2, dash="dash"), row=1, col=1)
    mudancas = []
    for p, c, simb, traco, fx in ((ref, AZUL, "circle", "solid", fr), (comp, LARANJA, "square", "dash", fc)):
        a = analise.amostras_reais(an, p, voltas[p])
        a = a[a["dist_m"].between(ini - 40, fim + 40)]
        mudancas += list(a["nGear"])
        leitura = [f"<b>{p}</b>: {num(v, 0)} km/h, acelerador {num(ac, 0)} %, {num(m, 0)}ª" + (", a travar" if t else "")
                   for v, ac, m, t in zip(a["Speed"], a["Throttle"], a["nGear"], a["Brake"])]
        for linha, col, forma in ((2, "Speed", "linear"), (3, "Throttle", "linear"), (4, "nGear", "hv")):
            fig.add_scatter(x=a["dist_m"], y=a[col], mode="lines+markers", name=f"{p}, volta {int(voltas[p])}", legendgroup=p, showlegend=linha == 2,
                            line=dict(color=c, width=2.5, dash=traco, shape=forma), marker=dict(symbol=simb, size=7, color=c),
                            meta={(2, ref): "vel-ref", (2, comp): "vel-comp"}.get((linha, p)),
                            hovertext=leitura, hoverinfo="text" if linha == 2 else "skip", row=linha, col=1)
        g = an.alinhada[(an.alinhada["Driver"] == p) & (an.alinhada["LapNumber"] == voltas[p])
                        & an.alinhada["dist_m"].between(ini, fim)]
        fig.add_scatter(x=g["dist_m"], y=np.where(g["Brake"], p, None), mode="lines", line=dict(color=c, width=11),
                        showlegend=False, connectgaps=False, hoverinfo="skip", row=5, col=1)
        for ponto in ("d_trav_m", "d_apex_m", "d_saida_m"):
            fig.add_vline(x=fx[ponto], line=dict(color=c, width=1.5, dash=traco), row=2, col=1)
    for ponto, txt, lado in (("d_trav_m", "trava", "left"), ("d_apex_m", "apex", "right"), ("d_saida_m", "a fundo", "left")):
        # "apex" e "a fundo" podem ficar a poucos metros: cada um para o seu lado da linha
        fig.add_annotation(x=(max if ponto == "d_saida_m" else min)(fr[ponto], fc[ponto]), y=1, yref="y2 domain",
                           yanchor="bottom", xanchor=lado, text=txt, showarrow=False, row=2, col=1)
    for i, t in enumerate((f"Atraso de {comp} (s)", "km/h", "Acelerador (%)", "Mudança", "Travão"), 1):
        fig.add_annotation(text=t, showarrow=False, xref="paper", x=0, yref=f"y{i if i > 1 else ''} domain", y=1, xanchor="left", yanchor="bottom",
                           font=dict(size=14, color=TEXTO_SEC))
    # todos os canais no mesmo eixo de distância: o rato lê os cinco de uma vez. As linhas e os textos vão atrás das séries,
    # porque o Plotly não desenha bem o que aponta para um eixo sem séries
    fig.update_traces(xaxis="x5")
    fig.for_each_shape(lambda s: s.update(xref="x5 domain" if "domain" in s.xref else "x5"))
    fig.for_each_annotation(lambda a: a.update(xref="x5") if a.xref != "paper" else None)
    _base(fig, margin=dict(l=48, r=8, t=34, b=48), hovermode="x unified", hoversubplots="axis", plot_bgcolor="rgba(0,0,0,0)",
          legend=dict(orientation="h", x=1, xanchor="right", y=1.01, yanchor="bottom"))
    fig.update_xaxes(range=[ini, fim], showspikes=True, spikemode="across", spikethickness=1, spikecolor=CINZENTO, spikedash="solid",
                     unifiedhovertitle_text="%{x:.0f} m da volta")
    fig.update_xaxes(title_text="distância na volta (m)", row=5, col=1)
    fig.update_yaxes(nticks=4, row=1, col=1)
    fig.update_yaxes(range=[-6, 108], tickvals=[0, 50, 100], row=3, col=1)
    baixa, alta = int(min(mudancas)), int(max(mudancas))
    fig.update_yaxes(tickvals=list(range(baixa, alta + 1, max((alta - baixa + 1) // 2, 1))), range=[baixa - 0.5, alta + 0.5], row=4, col=1)
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=[comp, ref], range=[-0.6, 1.6], showgrid=False,
                     tickmode="array", tickvals=[comp, ref], row=5, col=1)
    return fig


def v2_fases(an: Analise, ref: str, comp: str, sel: int, est: str) -> go.Figure:
    """V2-B: em que fase da curva se ganha ou perde."""
    fases = analise.NOMES_FASES
    q = analise.comparar(an, ref, comp, melhor=est == "melhor").loc[[(f, sel) for f in fases]]
    v, m = q["dif"].to_numpy(float), q["margem"].to_numpy(float)
    claro = np.abs(v) > np.maximum(np.nan_to_num(m, nan=np.inf), config.PISO_DIF_S)
    fig = go.Figure(go.Bar(
        x=v, y=list(fases.values()), orientation="h", width=0.5,
        marker=dict(color=[cor("" if c else "nc", x) for c, x in zip(claro, v)], cornerradius=3),
        error_x=dict(type="data", array=m, color=GRAFITE, thickness=1.5, width=4),
        hovertext=[f"{n}: {comp} {'perde' if x > 0 else 'ganha'} {num(abs(x))} s (margem de erro ±{num(e)} s)" for n, x, e in zip(fases.values(), v, m)],
        hoverinfo="text"))
    for n, x, c in zip(fases.values(), v, claro):
        fig.add_annotation(xref="paper", x=1, y=n, xanchor="left", xshift=6, showarrow=False, align="left",
                           text=f"<b>{num(x, 3, True)}</b>" if c else f'<span style="color:{TEXTO_SEC}">{num(x, 3, True)} n.c.</span>')
    for texto, lado, desvio in ((f"{comp} ganha", "right", -8), (f"{comp} perde", "left", 8)):
        fig.add_annotation(x=0, yref="paper", y=1, yanchor="bottom", xanchor=lado, xshift=desvio, text=texto, showarrow=False,
                           font=dict(size=13, color=TEXTO_SEC))
    amp = max(float(np.nanmax(np.abs(v), initial=0)), 0.02)
    lim = min(float(np.nanmax(np.abs(v) + np.nan_to_num(m), initial=0.02)), 3 * amp) * 1.05
    _base(fig, height=190, showlegend=False, margin=dict(l=4, r=84, t=26, b=4))
    fig.add_vline(x=0, line=dict(color=GRAFITE, width=1))
    fig.update_xaxes(range=[-lim, lim], visible=False)
    fig.update_yaxes(autorange="reversed", automargin=True, showgrid=False, showline=False, ticks="", type="category", ticksuffix=" ")
    return fig


# ---------- V3: consistência ----------

def _enxame(v: np.ndarray, dx: float, dy: float) -> np.ndarray:
    """Desvio horizontal de cada ponto para não se taparem, o mais perto possível do centro."""
    desvio, postos = np.zeros(len(v)), []
    for i in np.argsort(np.abs(v - np.median(v))):
        vizinhos = [j for j in postos if abs(v[j] - v[i]) < dy]
        for k in range(4 * len(v)):
            x = (k + 1) // 2 * (1 if k % 2 else -1) * dx / 2
            if all(((x - desvio[j]) / dx) ** 2 + ((v[i] - v[j]) / dy) ** 2 >= 0.98 for j in vizinhos):
                break
        desvio[i] = x
        postos.append(i)
    return desvio


def v3_pontos(an: Analise, ref: str, comp: str, sel: int, so_padroes: bool, altura: int) -> go.Figure:
    """V3-A: cada volta é um ponto; o traço preto é a mediana, com a margem de erro.

    Corrida: um ponto por volta com a diferença entre os dois nessa volta.
    Qualificação: as voltas de cada piloto, medidas a partir da mediana da referência.
    """
    c = visiveis(an.consistencia, so_padroes).sort_values("Curva").reset_index(drop=True)
    n = nomes(an)
    d = analise.diferencas_por_volta(an, ref, comp)["t_seg"]
    series = [(comp, "square", 0.18, d)]
    if an.base.emparelhada:
        series = [("", "circle", 0.0, d)]
    else:
        r = analise.medidas_por_volta(an, ref, an.base.voltas_ref)["t_seg"]
        series.insert(0, (ref, "circle", -0.18, r - r.median()))
    pontos = np.concatenate([s[3][c["Curva"]].to_numpy(float).ravel() for s in series])
    # uma volta muito fora do habitual (mais de 3 amplitudes interquartis) não pode espremer as outras: fica na borda, num triângulo
    q1, q3 = np.nanquantile(pontos, [0.25, 0.75])
    pontos = np.append(pontos[(pontos >= q1 - 3 * (q3 - q1)) & (pontos <= q3 + 3 * (q3 - q1))], [-0.02, 0.02])
    baixo, alto = pontos.min(), pontos.max()
    # as margens de erro também têm de caber, a não ser que sejam enormes (poucas voltas)
    m, folga = c["margem_s"].fillna(0), (alto - baixo) / 2
    baixo, alto = (float(np.clip(x, baixo - folga, alto + folga)) for x in (min(baixo, (c["dif_med_s"] - m).min()), max(alto, (c["dif_med_s"] + m).max())))
    folga = 0.05 * (alto - baixo)
    # tamanho de um ponto (9 px) nas unidades dos eixos, para uma largura de cerca de 880 px e a altura mínima do gráfico
    dx, dy = 9.5 * len(c) / 880, 9.5 * (alto - baixo + 2 * folga) / (altura - 84)
    fig = go.Figure()
    pos = c.index[c["Curva"] == sel]
    if len(pos):
        fig.add_vrect(x0=pos[0] - 0.5, x1=pos[0] + 0.5, fillcolor=AREIA, line_width=0, layer="below", name="faixa")
    fig.add_hline(y=0, line=dict(color=GRAFITE, width=1), layer="below")
    fora = False
    for p, simb, desl, valores in series:
        x, y, cores, curva, txt, simbolos = [], [], [], [], [], []
        largo = 0.16 if p else 0.46                          # meia largura disponível para os pontos de cada curva
        for i, r in c.iterrows():
            v = valores[r["Curva"]].dropna()
            visto = v.clip(baixo, alto).to_numpy(float)
            x += list(i + desl + np.clip(_enxame(visto, dx, dy), -largo, largo)) if len(v) else []
            y += list(visto)
            simbolos += ["triangle-up" if a > alto else "triangle-down" if a < baixo else simb for a in v]
            fora = fora or bool(((v > alto) | (v < baixo)).any())
            # corrida: cor de quem perde nessa volta; qualificação: cor do piloto
            cores += [AZUL_LEVE] * len(v) if p == ref else [cor(r["Estado"], 1 if p else a) for a in v]
            curva += [int(r["Curva"])] * len(v)
            txt += [f"<b>{nome_completo(an, int(r['Curva']))}</b><br>{p + ', ' if p else ''}volta {int(l)}: {num(a, 3, True)} s" for l, a in v.items()]
        fig.add_scatter(x=x, y=y, mode="markers", customdata=curva, hovertext=txt, hoverinfo="text", showlegend=False, meta=f"voltas-{p or comp}",
                        marker=dict(symbol=simbolos, size=[9 if s == simb else 12 for s in simbolos], color=cores, opacity=1,
                                    line=dict(color="white", width=1)))
        if p:
            fig.add_scatter(x=[None], y=[None], mode="markers", name=p, marker=dict(symbol=simb, size=10, color=AZUL_LEVE if p == ref else LARANJA))
    if an.base.emparelhada and (c["Estado"] == "padrao").any():
        for nome, k in ((f"{comp} perde", LARANJA), (f"{comp} ganha", AZUL)):
            fig.add_scatter(x=[None], y=[None], mode="markers", name=nome, marker=dict(size=10, color=k))
    if not an.base.emparelhada:
        fig.add_scatter(x=c.index + series[0][2], y=[0] * len(c), mode="markers", hoverinfo="skip", showlegend=False,
                        marker=dict(symbol="line-ew", size=30, line=dict(color=GRAFITE, width=3)))
    fig.add_scatter(x=c.index + series[-1][2], y=c["dif_med_s"], mode="markers", name="mediana e margem de erro", hoverinfo="skip",
                    marker=dict(symbol="line-ew", size=30, line=dict(color=GRAFITE, width=3)),
                    error_y=dict(type="data", array=c["margem_s"], color=GRAFITE, thickness=2, width=7))
    if (c["Estado"] == "nc").any():
        fig.add_scatter(x=[None], y=[None], mode="markers", name="n.c. (não conclusivo)", marker=dict(size=10, color=CINZENTO))
    if fora:
        fig.add_scatter(x=[None], y=[None], mode="markers", name="fora da escala", marker=dict(symbol="triangle-up-open", size=10, color=GRAFITE))
    _base(fig, height=altura, margin=dict(l=58, r=8, t=34, b=50), hovermode="closest")
    fig.update_xaxes(tickvals=list(c.index), showgrid=False, showline=False, ticks="", range=[-0.5, max(len(c), 1) - 0.5], ticktext=[
        (f"<b>{n[r.Curva]}</b>" if r.Curva == sel else n[r.Curva]) + f"<br>{r.n_voltas} de {r.n_total}" + (" n.c." if r.Estado == "nc" else "")
        for r in c.itertuples()])
    fig.update_yaxes(range=[baixo - folga, alto + folga], ticksuffix=" s ")
    return fig


def v3_ritmo(an: Analise, ref: str, comp: str) -> go.Figure:
    """V3-F: tempo de cada volta válida dos dois. Cheias, as voltas comparadas; vazias, as que ficam de fora."""
    v = an.laps[an.laps["Valida"].astype(bool) & an.laps["Driver"].isin([ref, comp])]
    ultima, fora = int(v["LapNumber"].max()), False
    fig = go.Figure()
    for p, voltas, c, simb, traco in ((ref, an.base.voltas_ref, AZUL, "circle", "solid"), (comp, an.base.voltas_comp, LARANJA, "square", "dash")):
        # uma posição por volta da sessão: sem volta válida, a linha interrompe-se
        g = v[v["Driver"] == p].drop_duplicates("LapNumber").set_index("LapNumber").reindex(range(1, ultima + 1))
        usa = g.index.isin(voltas)
        fora = fora or bool((g["LapTime"].notna() & ~usa).any())
        pneu = [f"<br>{a} com {num(b, 0)} voltas" if pd.notna(b) else "" for a, b in zip(g["Compound"], g["TyreLife"])] if "TyreLife" in g else [""] * len(g)
        fig.add_scatter(x=[None], y=[None], mode="lines+markers", name=p, line=dict(color=c, width=2, dash=traco), marker=dict(symbol=simb, size=8, color=c))
        fig.add_scatter(x=g.index, y=g["LapTime"], mode="lines+markers", showlegend=False, line=dict(color=c, width=2, dash=traco),
                        marker=dict(symbol=simb, size=8, color=[c if u else "white" for u in usa], line=dict(color=c, width=1.5)),
                        hovertext=[f"<b>{p}</b>, volta {k}: {tempo(t)}{x}" if pd.notna(t) else "" for k, t, x in zip(g.index, g["LapTime"], pneu)], hoverinfo="text")
    if fora:
        fig.add_scatter(x=[None], y=[None], mode="markers", name="fora da comparação", marker=dict(size=8, color="white", line=dict(color=TEXTO_SEC, width=1.5)))
    baixo, alto = float(v["LapTime"].min()), float(v["LapTime"].max())
    passo = next(x for x in (0.1, 0.2, 0.5, 1, 2, 5, 10, 60) if (alto - baixo) / x <= 5)
    marcas = np.arange(np.ceil(baixo / passo), np.floor(alto / passo) + 1) * passo
    _base(fig, height=214, margin=dict(l=58, r=8, t=28, b=48), hovermode="closest")
    fig.update_xaxes(title_text="volta", showgrid=False, range=[0, ultima + 1])
    fig.update_yaxes(tickvals=marcas, ticktext=[tempo(t, 1 if passo < 1 else 0) + " " for t in marcas])
    return fig


# ---------- V5: guia ----------

def _nomes_no_tracado(pontos: dict[str, np.ndarray], marcas: dict[str, np.ndarray], pista: np.ndarray, legenda: np.ndarray) -> dict[str, np.ndarray]:
    """Onde escrever o nome de cada ponto do guia (px, a contar do ponto): fora da pista e mais perto do seu ponto do que dos outros."""
    angulo, raio = (g.ravel() for g in np.meshgrid(np.arange(0, 2 * np.pi, np.pi / 8), (17, 24, 32)))
    sentido = np.column_stack([np.cos(angulo), np.sin(angulo)])
    centro, postos, desvios = pista.mean(axis=0), [(legenda, np.array([75, 12]))], {}
    for nome, p in pontos.items():
        meio = np.array([4 * len(nome), 9])                  # metade da largura e da altura do texto
        c = p + sentido * (raio[:, None] + meio)
        fora = (p - centro) / max(np.hypot(*(p - centro)), 1e-6)
        outros = np.vstack([v for k, v in marcas.items() if k != nome])
        ate_nomes = np.min([_ate(c, meio + m, q[None]) for q, m in postos], axis=0)
        custo = (raio * 0.3 - 5 * (sentido @ fora) + 6 * np.maximum(17 - _ate(c, meio, pista), 0) + np.maximum(40 - _ate(c, meio, outros), 0)
                 + 9 * np.maximum(6 - ate_nomes, 0))
        melhor = c[np.argmin(custo)]
        postos.append((melhor, meio))
        desvios[nome] = melhor - p
    return desvios


def v5_tracado(an: Analise, ref: str, comp: str, sel: int, est: str) -> go.Figure:
    """V5-A: onde cada piloto trava, passa no apex e acelera a fundo, sobre o traçado da curva."""
    tr = an.tracado
    pontos = {"d_trav_m": "trava", "d_apex_m": "apex", "d_saida_m": "a fundo"}
    m = {p: v.loc[sel, list(pontos)].astype(float) for p, v in analise.conducao(an, ref, comp, est == "melhor").items()}
    todos = pd.concat(m.values()).dropna()
    t = tr[tr["s_m"].between(todos.min() - 90, todos.max() + 90)]
    # margens (76 px) e largura da pista (30 px): o resto da altura depende da forma da curva
    altura = int(np.clip(106 + 430 * np.ptp(t["y_m"]) / max(np.ptp(t["x_m"]), 1), 220, 270))
    metros_px = max(np.ptp(t["x_m"]) / 430, np.ptp(t["y_m"]) / (altura - 106))
    fig = go.Figure()
    fig.add_scatter(x=t["x_m"], y=t["y_m"], mode="lines", line=dict(color=GRELHA, width=26, simplify=False), hoverinfo="skip", showlegend=False,
                    customdata=t["s_m"], meta="pista")
    fig.add_scatter(x=t["x_m"], y=t["y_m"], mode="lines", line=dict(color="white", width=2, dash="8px,8px", simplify=False), hoverinfo="skip",
                    showlegend=False)
    fig.add_annotation(x=t["x_m"].iloc[-1], y=t["y_m"].iloc[-1], ax=t["x_m"].iloc[-25], ay=t["y_m"].iloc[-25], axref="x", ayref="y",
                       showarrow=True, arrowhead=2, arrowsize=1.3, arrowwidth=2.5, arrowcolor=TEXTO_SEC, text="")
    for p, c, simb, tam in ((ref, AZUL, "circle", 22), (comp, LARANJA, "square", 12)):
        v = m[p].dropna()
        x, y = _na_pista(tr, v)
        fig.add_scatter(x=x, y=y, mode="markers", name=p, marker=dict(symbol=simb, size=tam, color=c, line=dict(color="white", width=2)),
                        hovertext=[f"<b>{p}</b>: {pontos[k]} aos {num(d, 0)} m da volta" for k, d in v.items()], hoverinfo="text")
    (mx, my), px = (t[["x_m", "y_m"]].max() + t[["x_m", "y_m"]].min()) / 2, metros_px / 2
    marcas = {txt: np.column_stack(_na_pista(tr, [v[k] for v in m.values() if pd.notna(v[k])])) / metros_px for k, txt in pontos.items()}
    marcas = {txt: v for txt, v in marcas.items() if len(v)}         # a primeira é a da referência, se ela tiver esse ponto
    desvios = _nomes_no_tracado({txt: v[0] for txt, v in marcas.items()}, marcas, t[["x_m", "y_m"]].to_numpy() / metros_px,
                                np.array([mx / metros_px - 155, my / metros_px + altura / 2 - 24]))
    for txt, (dx, dy) in desvios.items():
        x, y = marcas[txt][0] * metros_px
        fig.add_annotation(x=x, y=y, text=txt, showarrow=False, xshift=dx, yshift=dy, xanchor="center", yanchor="middle", font=dict(size=15))
    _base(fig, height=altura, margin=dict(l=56, r=56, t=40, b=36), hovermode="closest")
    fig.update_xaxes(visible=False, range=[mx - 460 * px, mx + 460 * px])
    fig.update_yaxes(visible=False, scaleanchor="x", range=[my - (altura - 76) * px, my + (altura - 76) * px])
    return fig


def v5_halteres(an: Analise, ref: str, comp: str, sel: int, est: str) -> go.Figure:
    """V5-B: os dois pilotos nas três métricas de cada curva."""
    mr, mc = analise.conducao(an, ref, comp, est == "melhor").values()
    estado = an.consistencia.set_index("Curva")["Estado"]
    curvas = [k for k in mr.index if k in mc.index and k in estado.index]
    n = nomes(an)
    linhas = np.arange(len(curvas))
    paineis = (("trava_m", "Travagem → apex (m)", " m"), ("v_min_kmh", "Velocidade mínima (km/h)", " km/h"),
               ("a_fundo_m", "Apex → acelerador (m)", " m"))
    fig = make_subplots(rows=1, cols=3, shared_yaxes=True, horizontal_spacing=0.03, subplot_titles=[p[1] for p in paineis])
    if sel in curvas:
        i = curvas.index(sel)
        fig.add_shape(type="rect", xref="paper", x0=0, x1=1, yref="y", y0=i - 0.5, y1=i + 0.5, fillcolor=AREIA, line_width=0, layer="below",
                      name="faixa")
    for j, (col, _, un) in enumerate(paineis, 1):
        a, b = mr.loc[curvas, col].to_numpy(float), mc.loc[curvas, col].to_numpy(float)
        fig.add_scatter(x=np.column_stack([a, b, np.full(len(a), np.nan)]).ravel(), y=np.repeat(linhas, 3), mode="lines",
                        line=dict(color=CINZENTO, width=4), hoverinfo="skip", showlegend=False, connectgaps=False, row=1, col=j)
        # referência maior e por baixo: vê-se mesmo quando os valores coincidem
        for p, v, c, s, t in ((ref, a, AZUL, "circle", 19), (comp, b, LARANJA, "square", 10)):
            fig.add_scatter(x=v, y=linhas, mode="markers", name=p, customdata=curvas, meta=f"{col}-{p}",
                            marker=dict(symbol=s, size=t, color=c, line=dict(color="white", width=1.5)),
                            hovertext=[f"<b>{nome_completo(an, k)}</b><br>{ref}: {num(x, 0)}{un}<br>{comp}: {num(z, 0)}{un}" for k, x, z in zip(curvas, a, b)],
                            hoverinfo="text", row=1, col=j)
    _base(fig, height=int(62 + min(34, 300 / max(len(curvas), 3)) * max(len(curvas), 3)), margin=dict(l=8, r=8, t=30, b=32), hovermode="closest", showlegend=False)
    fig.update_yaxes(range=[len(curvas) - 0.5, -0.5], automargin=True, showline=False, ticks="", showgrid=False, tickvals=list(linhas), ticktext=[
        (f"<b>{n[k]}</b>" if k == sel else n[k]) + (" n.c." if estado[k] == "nc" else "") + " " for k in curvas])
    fig.update_xaxes(nticks=5, showline=False)
    fig.update_annotations(font=dict(size=15, color=GRAFITE))
    return fig

"""App de comparação de telemetria entre dois pilotos (AVI, m3).

Uso:  docker compose up   ou   python app.py   ->  http://127.0.0.1:8050
Lê só as sessões já guardadas em cache/tabelas; não precisa de internet.
"""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import pandas as pd
from dash import ALL, ClientsideFunction, Dash, Input, Output, State, ctx, dcc, html, no_update

import analise
import config
import vistas
from formato_dados import Analise, carregar, data_sessao, evento, existe, nomes_pilotos
from vistas import num

TABELAS = os.path.join(analise.CACHE, "tabelas")
TIPOS = {"Q": "qualificação", "R": "corrida", "S": "sprint", "SQ": "qualificação sprint",
         "FP1": "treino livre 1", "FP2": "treino livre 2", "FP3": "treino livre 3"}
CONFIRMA = {"Q": "R", "SQ": "S"}          # sessão que confirma os padrões da qualificação (m2, 5.3)
CARTOES = 3                               # a analista leva duas ou três prioridades ao debrief (m2, 5.8)
VISTAS = {"panorama": "Panorama da volta", "detalhe": "Detalhe da curva", "consistencia": "Consistência",
          "prioridades": "Prioridades", "guia": "Guia de referência"}      # os nomes e a ordem do m2 (4): explorar e depois agir


# ---------- dados (em memória: cada sessão carrega uma vez) ----------

def nome_sessao(pasta: str) -> str:
    """"2024_Italian_Grand_Prix_R" -> "GP de Itália 2024, corrida"."""
    ano, _, gp = evento(pasta).partition("_")
    tipo = pasta.rpartition("_")[2]
    nome = "Dados ilustrativos" if ano == "ILUSTRATIVO" else f"GP {config.EVENTOS.get(gp, gp.replace('_', ' '))} {ano}"
    return f"{nome}, {TIPOS.get(tipo, tipo)}"


def pastas() -> list[str]:
    """Sessões em cache com as tabelas todas de que a análise precisa."""
    if not os.path.isdir(TABELAS):
        return []
    return [p for p in os.listdir(TABELAS) if all(existe(os.path.join(TABELAS, p), t) for t in ("laps", "car_data", "pos_data"))]


def sessoes() -> list[dict]:
    """Sessões para escolher, da mais recente para a mais antiga. As ilustrativas só aparecem se não houver outras."""
    todas = pastas()
    reais = [p for p in todas if not p.startswith("ILUSTRATIVO")]
    ordem = sorted(reais or todas, key=lambda p: (data_sessao(os.path.join(TABELAS, p)), p), reverse=True)
    return [{"value": p, "label": nome_sessao(p)} for p in ordem]


@lru_cache(maxsize=4)
def base(pasta: str) -> Analise:
    return analise.aplicar_validade(carregar(os.path.join(TABELAS, pasta)), pasta.rpartition("_")[2])


@lru_cache(maxsize=32)
def par(pasta: str, ref: str, comp: str, composto: str | None, excluidas: tuple) -> Analise:
    return analise.analisar(base(pasta), ref, comp, analise.Filtros(composto=composto, excluidas=excluidas))


def chave(p: dict) -> tuple:
    """O que define uma análise, numa forma que serve de chave às memórias (lru_cache)."""
    return p["sessao"], p["ref"], p["comp"], p["composto"], p["limiar"], tuple(p["excluidas"])


def obter(p: dict) -> Analise:
    """Análise do par com o limiar de consistência atual (só reclassifica, não realinha)."""
    return classificada(*chave(p))


@lru_cache(maxsize=64)
def classificada(sessao: str, ref: str, comp: str, composto: str | None, limiar: int, excluidas: tuple) -> Analise:
    voltas = tuple((d, float(n)) for d, n in (e.split("|") for e in excluidas))
    filtros = analise.Filtros(composto=composto, consistencia_min=limiar / 100)
    return analise.classificar(par(sessao, ref, comp, composto, voltas), ref, comp, filtros)


def validas(pasta: str) -> pd.DataFrame:
    v = base(pasta).laps
    return v[v["Valida"].astype(bool)]


def pilotos(pasta: str) -> tuple[list[str], dict[str, str]]:
    """Pilotos com voltas válidas e a equipa de cada um. Corrida: pela classificação; resto: pela melhor volta."""
    v = validas(pasta)
    ordem = list(v.groupby("Driver")["LapTime"].min().sort_values().index)
    if analise.e_corrida(base(pasta)) and "Position" in v:
        ultima = base(pasta).laps.sort_values("LapNumber").groupby("Driver").tail(1)
        chegada = ultima.sort_values(["LapNumber", "Position"], ascending=[False, True])["Driver"]
        ordem = [d for d in chegada if d in set(ordem)]
    return ordem, (v.groupby("Driver")["Team"].first().to_dict() if "Team" in v else {})


def par_por_omissao(pasta: str) -> tuple[str | None, str | None]:
    """O primeiro da sessão contra o companheiro de equipa, que tem o mesmo carro (m2, 5.5)."""
    ordem, equipa = pilotos(pasta)
    ref = ordem[0] if ordem else None
    return ref, next((p for p in ordem[1:] if equipa.get(p) is not None and equipa.get(p) == equipa.get(ref)), ordem[1] if len(ordem) > 1 else None)


def confirmacao(an: Analise, p: dict) -> dict[int, bool] | None:
    """Qualificação: que curvas repetem o padrão na corrida do mesmo evento? None = não se aplica; vazio = sem corrida."""
    tipo = p["sessao"].rpartition("_")[2]
    if tipo not in CONFIRMA:
        return None
    corrida = next((s for s in pastas() if evento(s) == evento(p["sessao"]) and s.endswith("_" + CONFIRMA[tipo])), None)
    if corrida is None:
        return {}
    try:
        return analise.repete_na_corrida(an, obter({**p, "sessao": corrida, "composto": None, "excluidas": []}))
    except ValueError:               # um dos dois não tem voltas válidas na corrida
        return {}


# ---------- página ----------

def lista(**k) -> dcc.Dropdown:
    return dcc.Dropdown(maxHeight=420, labels={
        "select_all": "Escolher todas", "deselect_all": "Não escolher nenhuma", "selected_count": "{num_selected}", "search": "Procurar",
        "clear_search": "Limpar a procura", "clear_selection": "Limpar", "no_options_found": "Nada encontrado"}, **k)


def campo(rotulo: str, comp, classe: str = "") -> html.Div:
    return html.Div([html.Label(rotulo, htmlFor=getattr(comp, "id", None)), comp], className=f"campo {classe}")


def grafico(nome: str, fig, altura: str = "") -> dcc.Graph:
    """altura: a do CSS, para os gráficos que ocupam o ecrã; sem ela, a da figura. A largura adapta-se sempre."""
    if altura:
        fig.layout.height = None        # com as duas alturas, o gráfico aparecia com a da figura e esticava já à vista
    return dcc.Graph(id={"tipo": "grafico", "nome": nome}, figure=fig, config={"displayModeBar": False, "responsive": True},
                     style={"height": altura or f"{fig.layout.height}px"})


def pintado(nome: str, opcoes: dict[str, str], valor: str | None = None) -> html.Div:
    """Botões de opção com a escolhida pintada de branco (a tinta, que desliza de uma para outra em assets/movimento.js).

    São botões nativos: ao contrário de dcc.Tabs, funcionam com teclado e leitor de ecrã.
    """
    return html.Div(className="pintado", children=[
        dcc.RadioItems(id=nome, value=valor, inline=True, options=[{"label": t, "value": v} for v, t in opcoes.items()]),
        html.Div(className="tinta")])


# eager_loading: o Plotly carrega com a página, para o primeiro gráfico não chegar atrasado
app = Dash(__name__, title="Comparar dois pilotos", suppress_callback_exceptions=True, eager_loading=True)


def layout():
    ops = sessoes()
    if not ops:
        return html.H1("Ainda não há sessões em cache/tabelas.", className="vazio")
    return html.Div(className="app", children=[
        dcc.Store(id="params"), dcc.Store(id="curva"), dcc.Store(id="cena"),
        html.Header(className="topo", children=[
            html.Div(className="grelha", children=[
                campo("Referência", lista(id="ref", clearable=False), "lugar ref"),
                html.Button("⇄", id="trocar", title="Trocar os dois pilotos", **{"aria-label": "Trocar os dois pilotos"}),
                campo("Comparado", lista(id="comp", clearable=False), "lugar comp")]),
            html.Div(id="resumo")]),
        html.Aside(className="palco", children=[
            campo("Sessão", lista(id="sessao", options=ops, value=ops[0]["value"], clearable=False, searchable=False)),
            html.Div(className="opcoes", children=[
                pintado("estatistica", {"mediana": "Todas as voltas", "melhor": "Melhor volta"}),
                html.Details(className="filtros", children=[html.Summary("Filtros", id="filtros"), html.Div(className="mais", children=[
                    campo("Pneu", lista(id="composto", placeholder="Todos")),
                    campo("Tirar voltas", lista(id="excluir", multi=True, placeholder="Nenhuma")),
                    campo("Voltas no mesmo sentido para ser padrão", dcc.Slider(
                        id="limiar", min=50, max=100, step=5, value=int(config.CONSISTENCIA_MIN * 100), marks={50: "50%", 70: "70%", 100: "100%"},
                        allow_direct_input=False, tooltip={"placement": "bottom", "template": "{value}%"}, updatemode="mouseup")),
                    dcc.Checklist(id="so_padroes", options=[{"label": "Mostrar só os padrões", "value": "sim"}], value=[])])])]),
            html.Div(className="pista", children=[
                html.Div(id="circuito"),              # desenhado por assets/movimento.js com os números de vistas.cena
                html.Button(id="repetir", title="Repetir a volta", **{"aria-label": "Repetir a volta"})]),
            html.H2("Contribuição de cada curva"), html.Div(id="barras")]),
        html.Main([
            html.Div(id="aviso"),
            html.Div(className="separadores", children=[
                pintado("vista", VISTAS, "panorama"), html.Button("Guardar em PDF", id="imprimir")]),
            html.Div(className="mesa", children=[html.Div(id="folha"), html.Div(id="conteudo")])]),
    ])


app.layout = layout


# ---------- o que se compara ----------

@app.callback(Output("ref", "options"), Output("ref", "value"), Output("comp", "options"), Output("comp", "value"),
              Output("composto", "options"), Output("composto", "value"), Output("estatistica", "value"), Input("sessao", "value"))
def escolher_sessao(pasta):
    ordem, equipa = pilotos(pasta)
    nome = nomes_pilotos(os.path.join(TABELAS, pasta))
    ops = [{"value": p, "search": f"{p} {nome.get(p, '')} {equipa.get(p, '')}",
            "label": html.Span([html.B(nome.get(p, p)), html.Small(", ".join(t for t in (p if p in nome else "", equipa.get(p, "")) if t))],
                               className="op")} for p in ordem]
    ref, comp = par_por_omissao(pasta)
    v = validas(pasta)
    comps = sorted(v["Compound"].dropna().unique()) if "Compound" in v else []
    # na corrida conta a mediana das voltas; na qualificação, a melhor (m2, 5.4)
    return ops, ref, ops, comp, comps, None, "mediana" if analise.e_corrida(base(pasta)) else "melhor"


@app.callback(Output("excluir", "options"), Output("excluir", "value"),
              Input("sessao", "value"), Input("ref", "value"), Input("comp", "value"))
def voltas_que_se_podem_tirar(pasta, ref, comp):
    if not ref or not comp:
        return [], []
    v = validas(pasta)
    v = v[v["Driver"].isin([ref, comp])].sort_values(["Driver", "LapNumber"])
    if analise.e_corrida(base(pasta)):      # na corrida a volta sai para os dois
        n = v["LapNumber"].value_counts()
        return [{"label": f"volta {int(k)}", "value": f"*|{int(k)}"} for k in sorted(n[n == 2].index)], []
    return [{"label": f"{r.Driver}, volta {int(r.LapNumber)} ({vistas.tempo(r.LapTime)})",
             "value": f"{r.Driver}|{int(r.LapNumber)}"} for r in v.itertuples()], []


def diferenca_total(an: Analise, p: dict, est: str) -> tuple[float, float]:
    """Diferença por volta e margem de erro; na melhor volta não há margem, porque são os tempos oficiais."""
    if est == "melhor":
        return float(an.diferenca["dif_s"].iloc[-1]), 0.0
    fim = analise.diferenca_mediana(an, p["ref"], p["comp"]).iloc[-1]
    return float(fim["dif_s"]), float(fim["margem_s"])


def indicador(valor: str, rotulo: str, nc: bool = False) -> html.Div:
    """Como a placa que a equipa mostra na reta da meta: uma peça por algarismo. O leitor de ecrã lê o valor inteiro."""
    pecas = [html.I(c, className="peca" if c.isdigit() or c in "+−" else "solta") for c in valor]
    return html.Div(className="indicador", children=[
        html.Span(f"{valor}{' n.c.' if nc else ''}", className="so-leitor"),
        html.Span([*pecas, html.Small("n.c.") if nc else None], className="placa", **{"aria-hidden": "true"}), html.Span(rotulo, className="rotulo")])


def barras(an: Analise, p: dict) -> list:
    """V1-B: que curvas pesam mais, com a margem de erro. As linhas ficam pela ordem da pista e é o lugar que as arruma, para
    deslizarem quando a ordem muda."""
    lista_ = vistas.curvas(an, p["ref"], p["comp"], p["est"], p["so"])
    n = sum(c["lugar"] is not None for c in lista_)
    amp = max(max(abs(c["valor"]) for c in lista_), 0.02)
    # margens enormes (poucas voltas) saem do gráfico em vez de esconderem as barras
    lim = min(max(abs(c["valor"]) + (0 if pd.isna(c["margem"]) else c["margem"]) for c in lista_), 3 * amp) * 1.05
    erro = analise.DUAS_VOLTAS_95 * config.ERRO_TROCO_S if p["est"] == "melhor" else 0
    lim = max(lim, erro * 1.15)

    def linha(c: dict) -> html.Button:
        margem = 0 if pd.isna(c["margem"]) else c["margem"]
        ini, fim = (max(-1.0, min(1.0, (c["valor"] + s * margem) / lim)) for s in (-1, 1))
        return html.Button(
            id={"tipo": "linha", "curva": c["curva"]}, className=f"linha {c['estado']}" + (" fora" if c["lugar"] is None else ""),
            style={"--lugar": n if c["lugar"] is None else c["lugar"], "--v": round(c["valor"] / lim, 4), "--ini": round(ini, 4), "--amp": round(fim - ini, 4)},
            disabled=c["lugar"] is None, **{"data-curva": c["curva"], "aria-label": f"{c['nome']} {c['local']}: {'; '.join(c['frases'])}"},
            children=[html.Span([html.B(c["nome"]), f" {c['local']}"], className="nome"),
                      html.Span([html.I(className="barra"), html.I(className="margem") if margem else None], className="eixo"),
                      html.Span([html.B(num(c["valor"], 3, True)), " n.c." if c["estado"] == "nc" else None], className="valor")])

    return [html.Div([html.Span(f"{p['comp']} ganha"), html.Span(f"{p['comp']} perde")], className="sentidos"),
            html.Div(className="linhas", style={"--n": max(n, 1), "--alto": f"min(40px, 4.9vh, {36 / max(len(lista_), 1):.2f}vh)", "--erro": round(erro / lim, 4)},
                     children=[html.Div(className="faixa"), *map(linha, lista_)]),
            None if n else html.P("Sem padrões.", className="nota")]


@app.callback(Output("params", "data"), Output("curva", "data"), Output("cena", "data"), Output("barras", "children"),
              Output("resumo", "children"), Output("aviso", "children"), Output("filtros", "children"),
              Input("sessao", "value"), Input("ref", "value"), Input("comp", "value"), Input("composto", "value"), Input("limiar", "value"),
              Input("excluir", "value"), Input("estatistica", "value"), Input("so_padroes", "value"), State("curva", "data"))
def preparar(pasta, ref, comp, composto, limiar, excluidas, est, so, curva):
    ligados = bool(composto) + bool(excluidas) + bool(so) + (limiar != int(config.CONSISTENCIA_MIN * 100))
    rotulo = f"Filtros ({ligados})" if ligados else "Filtros"

    def nada(texto: str) -> tuple:
        return None, None, None, None, None, html.P(texto, className="aviso"), rotulo

    if not ref or not comp:
        return nada("Escolhe dois pilotos.")
    p = {"sessao": pasta, "ref": ref, "comp": comp, "composto": composto, "limiar": limiar, "excluidas": excluidas or [], "so": bool(so), "est": est}
    try:
        an = obter(p)
    except ValueError as e:
        return nada(f"Não é possível comparar: {e}.")
    novo_par = not {t.split(".")[0] for t in ctx.triggered_prop_ids} <= {"composto", "limiar", "excluir", "estatistica", "so_padroes"}
    if novo_par or curva not in set(an.consistencia["Curva"]):
        # começa na maior prioridade; sem prioridades, na maior diferença
        c = an.prioridades if len(an.prioridades) else an.consistencia.sort_values("dif_med_s", ascending=False)
        curva = int(c["Curva"].iloc[0])
    b, n, c = an.base, len(an.base.voltas_ref), an.consistencia
    dif, margem = diferenca_total(an, p, est)
    nome = nomes_pilotos(os.path.join(TABELAS, pasta))
    resumo = [
        html.P(f"{nome_sessao(pasta)}: {nome.get(comp, comp)} comparado com {nome.get(ref, ref)}", className="so-impressao"),
        indicador(f"{num(dif, 3, True)} s", "na melhor volta" if est == "melhor" else f"por volta (±{num(margem)} s)",
                  nc=est != "melhor" and not abs(dif) > margem),       # também quando a margem é nula, por haver uma só volta
        indicador(f"{int((c['Estado'] == 'padrao').sum())} de {len(c)}", "curvas com padrão"),
        indicador(f"{n} de {b.comuns}", "voltas comparadas") if b.emparelhada else indicador(f"{n} e {len(b.voltas_comp)}", "voltas válidas")]
    avisos = ([f"Sem padrões: {b.impedimento}."] if b.impedimento else []) + (["Dados ilustrativos."] if pasta.startswith("ILUSTRATIVO") else [])
    return p, curva, vistas.cena(an, ref, comp, est), barras(an, p), resumo, [html.P(t, className="aviso") for t in avisos], rotulo


# ---------- o que se passa só no browser (assets/movimento.js) ----------

def no_browser(funcao: str, *ligacoes, **k) -> None:
    app.clientside_callback(ClientsideFunction("avi", funcao), *ligacoes, **k)


no_browser("trocar", Output("ref", "value", allow_duplicate=True), Output("comp", "value", allow_duplicate=True),
           Input("trocar", "n_clicks"), State("ref", "value"), State("comp", "value"), prevent_initial_call=True)
# um clique num cartão ou num gráfico escolhe a curva para todas as vistas; nas barras e no circuito é assets/movimento.js que a escolhe
no_browser("escolher", Output("curva", "data", allow_duplicate=True), Output("vista", "value"),
           Input({"tipo": "cartao", "curva": ALL, "vista": ALL}, "n_clicks"), Input({"tipo": "grafico", "nome": ALL}, "clickData"), prevent_initial_call=True)
no_browser("esperar", Input("sessao", "value"))            # à parte: a outra só corre depois de o servidor dizer quem são os pilotos
no_browser("esperar", *(Input(i, "value") for i in ("ref", "comp", "composto", "excluir")))
no_browser("cena", Input("cena", "data"))
no_browser("partir", Input("vista", "value"), Input("curva", "data"), Input("params", "data"))
no_browser("repetir", Input("repetir", "n_clicks"), prevent_initial_call=True)
no_browser("imprimir", Input("imprimir", "n_clicks"), prevent_initial_call=True)


# ---------- vistas ----------

def cabecalho(texto: str, *resto) -> html.Div:
    return html.Div([html.H2(texto), *resto], className="titulo")


def voltas_usadas(an: Analise, est: str) -> html.Span:
    n, m = len(an.base.voltas_ref), len(an.base.voltas_comp)
    return html.Span("melhor volta de cada um" if est == "melhor" else f"mediana de {n if an.base.emparelhada else f'{n} e {m}'} voltas", className="nota")


def ver_prioridades(an, p, sel, so, est):
    """V4-A. Um cartão por padrão de perda, do maior para o menor."""
    pr, ref, comp = an.prioridades, p["ref"], p["comp"]
    if pr.empty:
        return [html.P("Sem recomendações." if an.base.impedimento else f"Nenhuma curva em que {comp} perca tempo de forma consistente.", className="nada")]
    confirma, sitio, maior = confirmacao(an, p), vistas.locais(an), pr["tempo_potencial_s"].max()
    por_volta = analise.diferencas_por_volta(an, ref, comp, ["t_seg"])["t_seg"]

    def cartao(i, r):
        k = int(r["Curva"])
        falta = confirma is not None and not confirma.get(k)
        estado = [] if confirma is None else [html.Span("Por confirmar na corrida" if falta else "Confirmado na corrida", className="estado")]
        # confiança: um bloco por volta comparada, pela ordem em que se fizeram; a laranja, aquelas em que comp perde
        corretor = [html.I(className="perde" if v > 0 else "") for v in por_volta[k].dropna()]
        return html.Article(
            id={"tipo": "prioridade", "curva": k}, className="cartao" + (" por-confirmar" if falta else ""), style={"--i": i}, **{"data-curva": k}, children=[
                html.Span(f"{i}", className="ordem"),
                html.Div(className="recorte", **{f"data-{a}": v for a, v in vistas.recorte(an, ref, k, r["Fase"]).items()}),
                html.Div(className="acao", children=[
                    html.H3([html.B(vistas.titulo(an, k)), html.Span(sitio[k]) if sitio[k] else None, html.Em(r["Fase"]) if r["Fase"] else None]),
                    html.P(r["Acao"]),
                    html.Div(className="tempo", children=[
                        html.Div(html.I(className="barra", style={"--v": round(r["tempo_potencial_s"] / maior, 4)}), className="calha"),
                        html.Strong(f"{num(r['tempo_potencial_s'], 3, True)} s"), html.Span("tempo potencial")])]),
                html.Div([html.Button(VISTAS[v], id={"tipo": "cartao", "curva": k, "vista": v}) for v in ("detalhe", "consistencia")], className="acoes"),
                html.Div(className="confianca", children=[
                    html.Div(corretor, className="corretor", **{"aria-hidden": "true"}),
                    html.Span(["Confiança: ", html.B(f"{r['confianca']} de {r['n_total']} voltas")]), *estado])])

    todos = [cartao(i, r) for i, (_, r) in enumerate(pr.iterrows(), 1)]
    corpo, resto = todos[:CARTOES], todos[CARTOES:]
    if resto:                            # o foco fica nas maiores; as outras abrem-se quando se quer
        corpo.append(html.Details(open=sel in set(pr["Curva"].iloc[CARTOES:]), children=[
            html.Summary(f"Mais {len(resto)} {'curva' if len(resto) == 1 else 'curvas'}"), html.Div(resto, className="cartoes")]))
    return [html.H2("Prioridades para o debrief", className="so-impressao"), html.Div(corpo, className="cartoes"), html.Div(className="moldura")]


def ver_panorama(an, p, sel, so, est):
    """V1-A. As barras (V1-B) e o traçado estão sempre à vista no painel."""
    return [cabecalho("Diferença de tempo acumulada ao longo da volta", voltas_usadas(an, est)),
            grafico("delta", vistas.v1_delta(an, p["ref"], p["comp"], sel, est), "clamp(340px, calc(100vh - var(--fora) - 80px), 720px)")]


def metricas(an, p, sel, est) -> html.Table:
    """O que cada piloto faz na curva (m2, 5.3). As distâncias contam a partir do apex da referência, para os dois."""
    melhor = est == "melhor"
    q = analise.comparar(an, p["ref"], p["comp"], melhor=melhor).xs(sel, level="Curva")
    r, c = (v.loc[sel] for v in analise.conducao(an, p["ref"], p["comp"], melhor).values())
    linhas = []
    for medida, valor, nome, un in (
            ("d_trav_m", "trava_m", "Travagem → apex (m)", "m"), ("v_trav_kmh", "v_trav_kmh", "Velocidade à chegada (km/h)", "km/h"),
            ("v_min_kmh", "v_min_kmh", "Velocidade mínima (km/h)", "km/h"), ("mudanca_apex", "mudanca_apex", "Mudança no apex", "ª"),
            ("d_saida_m", "a_fundo_m", "Apex → acelerador (m)", "m"), ("v_saida_kmh", "v_saida_kmh", "Velocidade à saída (km/h)", "km/h")):
        x, dif = q.loc[medida], c[valor] - r[valor]
        clara = dif != 0 and abs(x["dif"]) >= 1 if un == "ª" else analise.diferenca_clara(medida, x)     # mudança: outra em mais de metade das voltas
        texto = f"{num(abs(dif), 0)} m mais {'cedo' if x['dif'] < 0 else 'tarde'}" if un == "m" else num(dif, 0, True) + (" km/h" if un == "km/h" else "")
        fim = html.B(texto) if clara else html.Span("igual" if dif == 0 else "n.c.", className="nota")
        linhas.append(html.Tr([html.Th(nome, scope="row"), *(html.Td(num(v[valor], 0) + ("ª" if un == "ª" else "")) for v in (r, c)), html.Td(fim)]))
    return html.Table([html.Thead(html.Tr([html.Th(t, scope="col") for t in ("", p["ref"], p["comp"], "Diferença")])), html.Tbody(linhas)])


def ver_detalhe(an, p, sel, so, est):
    """V2-A e V2-B."""
    ref, comp = p["ref"], p["comp"]
    c = vistas.valores_curvas(an, ref, comp, est).set_index("Curva").loc[sel]
    valor = html.Strong(f"{num(c['valor'], 3, True)} s" + (" n.c." if c["Estado"] == "nc" else ""))
    return [cabecalho(vistas.titulo(an, sel) + (f", {vistas.locais(an)[sel]}" if vistas.locais(an)[sel] else ""), valor, voltas_usadas(an, est)),
            html.Div(className="duas", children=[
                html.Div([html.H3("Canais alinhados por distância"),
                          grafico("canais", vistas.v2_canais(an, ref, comp, sel, est), "clamp(440px, calc(100vh - var(--fora) - 108px), 740px)")]),
                html.Div([html.H3("Perda (+) ou ganho (−) por fase"), grafico("fases", vistas.v2_fases(an, ref, comp, sel, est)),
                          html.H3("Métricas da curva"), metricas(an, p, sel, est)])])]


def ver_consistencia(an, p, sel, so, est):
    """V3-A e, na corrida, V3-F. Usam sempre todas as voltas."""
    corrida = analise.e_corrida(an)
    if so and not (an.consistencia["Estado"] == "padrao").any():
        pontos = html.P("Sem padrões.")
    else:
        pontos = grafico("pontos", vistas.v3_pontos(an, p["ref"], p["comp"], sel, so, 270 if corrida else 440),
                         "clamp(250px, calc((100vh - var(--fora) - 101px) * .6), 620px)" if corrida else "clamp(440px, calc(100vh - var(--fora) - 80px), 720px)")
    return [cabecalho("Um ponto por volta, mediana a traço"), pontos,
            *([html.H3("Ritmo ao longo da sessão (voltas válidas)"),
               grafico("ritmo", vistas.v3_ritmo(an, p["ref"], p["comp"]), "clamp(170px, calc((100vh - var(--fora) - 101px) * .4), 400px)")] if corrida else [])]


def ver_guia(an, p, sel, so, est):
    """V5-A e V5-B."""
    ref, comp = p["ref"], p["comp"]
    m = analise.conducao(an, ref, comp, est == "melhor")[ref].loc[sel]
    ficha = [("Início da travagem", f"{num(m['trava_m'], 0)} m antes do apex"), ("Mudança no apex", f"{num(m['mudanca_apex'], 0)}ª"),
             ("Velocidade mínima", f"{num(m['v_min_kmh'], 0)} km/h"), ("Acelerador a fundo", f"{num(m['a_fundo_m'], 0)} m após o apex"),
             ("Incerteza", f"±{num(config.INCERTEZA_AMOSTRA_M, 0)} m")]
    nc = an.consistencia.set_index("Curva")["Estado"].loc[sel] == "nc"          # a referência vale, a diferença entre os dois não está confirmada
    return [cabecalho(f"{vistas.titulo(an, sel)}: referência de {ref}", html.Strong("n.c.", title="não conclusivo") if nc else None, voltas_usadas(an, est)),
            html.Div(className="duas", children=[
                grafico("tracado", vistas.v5_tracado(an, ref, comp, sel, est)),
                html.Dl([html.Div([html.Dt(a), html.Dd(b)]) for a, b in ficha], className="ficha")]),
            html.H3(f"{ref} (círculo) e {comp} (quadrado) em todas as curvas"),
            grafico("halteres", vistas.v5_halteres(an, ref, comp, sel, est), f"clamp({62 + 20 * len(an.consistencia)}px, calc(100vh - var(--fora) - 372px), 420px)")]


VER = {"panorama": ver_panorama, "detalhe": ver_detalhe, "consistencia": ver_consistencia, "prioridades": ver_prioridades, "guia": ver_guia}


@lru_cache(maxsize=256)
def pronta(vista: str, analise_: tuple, sel: int, so: bool, est: str) -> list:
    """Conteúdo de uma vista. Fica em memória: voltar a uma vista já vista é imediato."""
    p = dict(zip(("sessao", "ref", "comp", "composto", "limiar", "excluidas"), analise_))
    return VER[vista](obter(p), p, sel, so, est)


bastidores, pedido = ThreadPoolExecutor(max_workers=1), [0]


def adiantar(*tarefas: tuple) -> None:
    """Prepara em segundo plano o que se deve pedir a seguir, pela ordem dada: cada tarefa é (função, argumentos…).
    Um pedido novo faz esquecer o que ainda faltava do anterior."""
    pedido[0] += 1

    def fazer(tarefa: tuple, meu: int) -> None:
        if meu == pedido[0]:
            tarefa[0](*tarefa[1:])

    for t in tarefas:
        bastidores.submit(fazer, t, pedido[0])


@app.callback(Output("conteudo", "children"), Input("vista", "value"), Input("params", "data"), Input("curva", "data"))
def desenhar(vista, p, sel):
    if not p or not sel:
        return None
    if vista == "prioridades" and set(ctx.triggered_prop_ids) == {"curva.data"}:
        return no_update                 # os cartões são os mesmos; quem muda de cartão é a moldura, no browser
    curvas = [int(k) for k in obter(p).consistencia["Curva"]]
    if sel not in curvas:
        return no_update
    a = (chave(p), sel, p["so"], p["est"])
    feito = pronta(vista, *a)
    outras = [k for k in curvas if k != sel]
    adiantar(*((pronta, v, *a) for v in VER if v != vista), *((pronta, vista, a[0], k, *a[2:]) for k in outras if vista in ("detalhe", "guia")),
             (classificada, p["sessao"], p["comp"], p["ref"], p["composto"], p["limiar"], ()))       # os dois pilotos trocados
    return html.Div(feito, id={"tipo": "vista", "nome": vista}, className=f"vista v-{vista}",
                    **{"data-vista": vista, "data-chave": "|".join(map(str, (vista, *a)))})


if __name__ == "__main__":
    if not pastas():                   # sem dados reais, a app abre com as duas sessões ilustrativas
        from ferramentas import gerar_ilustrativo
        gerar_ilustrativo.main()
    abertas = [s["value"] for s in sessoes()][:base.cache_info().maxsize]
    base(abertas[0])                   # a primeira sessão fica logo em memória; as outras e os pares com que abrem, a seguir
    for s in abertas:
        bastidores.submit(lambda s: classificada(s, *par_por_omissao(s), None, int(config.CONSISTENCIA_MIN * 100), ()), s)
    # num contentor, HOST=0.0.0.0 deixa o Docker chegar à app; fora dele só este computador a vê
    app.run(debug=False, host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 8050)))

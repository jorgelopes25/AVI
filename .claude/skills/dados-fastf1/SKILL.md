---
name: dados-fastf1
description: Descarrega sessões do FastF1 para a pasta cache do projeto, analisa o que a API devolve (colunas, nulos, amostragem, voltas válidas, incerteza) e propõe o formato de dados do protótipo AVI, com documentação e validação.
---

# Analisar os dados do FastF1 e definir o formato de dados

Objetivo: (1) guardar localmente o resultado dos pedidos à API do FastF1 numa pasta `cache/` do projeto, para o trabalho e a demonstração não dependerem da internet nem do login; (2) analisar o que os dados realmente contêm; (3) propor, com base nessa análise, o melhor formato de dados para o protótipo (tarefa 1 do m3), justificado e verificável.

## Regras

- Nunca peças nem guardes credenciais da F1 TV. Se o login falhar, diz ao utilizador para correr no terminal dele `<python> -m fastf1 auth f1tv --authenticate` (ou usar a skill `testar-fastf1`).
- Não alteres o código existente do projeto (por exemplo `graficos_telemetria.py`). Só crias os ficheiros indicados abaixo.
- Tudo o que afirmares sobre os dados tem de vir dos perfis gerados (`cache/perfil/*.json`), não de memória.
- A pasta `cache/` não vai para o Git (o script cria `cache/.gitignore`).

## Passos

1. **Ambiente.** Usa `.venv/bin/python` se existir (Windows: `.venv\Scripts\python.exe`); senão `python3.12`/`python3.11`/`python3.10`. Garante `fastf1` instalado e instala também `pyarrow` (`<python> -m pip install -U fastf1 pyarrow`) para guardar em Parquet; sem `pyarrow` o script usa `csv.gz`.
2. **Script.** Cria `ferramentas/perfil_fastf1.py` com o conteúdo exato da secção "Script" (cria a pasta se não existir; se o ficheiro já existir e for diferente, pergunta antes de substituir).
3. **Sessões.** Usa as que o utilizador indicar; caso contrário, as três por omissão (qualificação e corrida do Mónaco 2026 e qualificação de Monza 2026), que cobrem poucas voltas, muitas voltas e um circuito rápido. Corre:
   `<python> ferramentas/perfil_fastf1.py --sessao "2026,Monaco,Q" --sessao "2026,Monaco,R" --sessao "2026,Italian Grand Prix,Q"`
   O primeiro download de cada sessão pode demorar alguns minutos; não interrompas. Se uma sessão falhar, continua com as outras e regista a falha.
4. **Análise.** Lê todos os `cache/perfil/*.json` e tira conclusões concretas, com números:
   - amostragem real de `car_data` e `pos_data` (Hz) e metros entre amostras em curva lenta e em reta: confirma ou corrige os "~4 Hz" e "12 a 20 m" do relatório m2;
   - voltas válidas por piloto na qualificação e na corrida e os motivos de exclusão mais frequentes: chega para o critério de consistência (70% das voltas)?
   - colunas com nulos relevantes (`Deleted`, `IsAccurate`, `TrackStatus`, `Compound`, `TyreLife`, `Sector*Time`);
   - valores estranhos: `Throttle` > 100 (erro), tipo e valores de `Brake`, `nGear`, `DRS`;
   - diferença de comprimento de volta entre pilotos (erro do alinhamento por distância integrada);
   - se há informação de curvas (`circuito`) em todas as sessões.
5. **Formato de dados.** Com base na análise, cria dois ficheiros:
   - `docs/formato_dados.md`, com:
     - três camadas: **bruta** (`cache/tabelas/<sessão>/`: laps, car_data, pos_data, results, curvas, tal como a API devolve, tempos em segundos); **alinhada** (amostras por piloto e volta reamostradas numa grelha comum de distância; escolhe o passo da grelha a partir dos metros entre amostras medidos e justifica); **derivada** (`metricas`, `resumo`, `prioridades`, `circuito`);
     - para cada tabela: chave, colunas, tipo, unidade (m, km/h, s, %), significado, origem (coluna do FastF1 ou cálculo) e que vista a usa (V1 a V5) e que tarefa (T1 a T5) serve;
     - as regras do relatório m2 refletidas no formato: fases delimitadas pelos pontos de cada piloto (t_aprox + t_trav + t_saida + t_resto = t_seg), incerteza em metros por ponto, n.c. como estado explícito, número de voltas junto de cada conclusão, mediana na corrida;
     - decisões e alternativas rejeitadas, com o motivo baseado nos números medidos (por exemplo formato longo vs largo, Parquet vs CSV, grelha por distância vs amostras brutas, guardar ou recalcular a camada derivada);
     - divergências com o relatório m2 que o texto do m3 terá de corrigir.
   - `formato_dados.py`, com: um dicionário `ESQUEMA` {tabela: {coluna: (dtype, unidade, descrição)}}; uma `dataclass` `Analise` com as tabelas como `pandas.DataFrame`; e uma função `validar(analise) -> list[str]` que verifica colunas e tipos, que as fases somam o segmento (tolerância 1 ms), que a confiança não excede as voltas válidas e que não há `Throttle` > 100 na camada alinhada. Testa `validar` com os dados ilustrativos de `graficos_telemetria.py` se existir (`carregar_sintetico`, `analisar`), adaptando os nomes só dentro de `formato_dados.py`.

## Resposta ao utilizador

Curta, em português de Portugal:
- sessões descarregadas (e falhas) e onde ficaram (`cache/`);
- 4 a 6 conclusões da análise, com números;
- o formato proposto num parágrafo (camadas e tabelas principais);
- divergências com o relatório m2;
- ficheiros criados.

## Script

```python
"""Descarrega sessões do FastF1 para ./cache e traça o perfil dos dados devolvidos.

Uso:  python perfil_fastf1.py [--sessao 2026,Monaco,Q] [--sessao 2026,Monaco,R] [--raiz .]
Escreve:
  cache/fastf1/                         cache HTTP do FastF1 (reutilizada em modo offline)
  cache/tabelas/<ano>_<gp>_<ses>/       laps, car_data, pos_data, results, curvas (parquet ou csv.gz)
  cache/perfil/<ano>_<gp>_<ses>.json    perfil da sessão (para o agente ler)
"""
import argparse, json, os, re, sys, time
import numpy as np
import pandas as pd

p = argparse.ArgumentParser()
p.add_argument("--sessao", action="append", help="ano,gp,sessão (repetível)")
p.add_argument("--raiz", default=".", help="pasta do projeto")
a = p.parse_args()
sessoes = a.sessao or ["2026,Monaco,Q", "2026,Monaco,R", "2026,Italian Grand Prix,Q"]

import fastf1

RAIZ = os.path.abspath(a.raiz)
CACHE = os.path.join(RAIZ, "cache")
for sub in ("fastf1", "tabelas", "perfil"):
    os.makedirs(os.path.join(CACHE, sub), exist_ok=True)
fastf1.Cache.enable_cache(os.path.join(CACHE, "fastf1"))
gi = os.path.join(CACHE, ".gitignore")
if not os.path.exists(gi):
    open(gi, "w").write("*\n!.gitignore\n")          # dados não vão para o Git

try:
    import pyarrow  # noqa: F401
    FMT = "parquet"
except ImportError:
    FMT = "csv.gz"

def guardar(df, pasta, nome):
    df = df.copy()
    for c in df.columns:                              # timedeltas em segundos, para qualquer leitor
        if pd.api.types.is_timedelta64_dtype(df[c]):
            df[c] = df[c].dt.total_seconds()
    caminho = os.path.join(pasta, f"{nome}.{FMT}")
    if FMT == "parquet":
        df.to_parquet(caminho, index=False)
    else:
        df.to_csv(caminho, index=False, compression="gzip")
    return os.path.relpath(caminho, RAIZ)

def resumo_colunas(df):
    return {c: {"dtype": str(df[c].dtype), "nulos_pct": round(float(df[c].isna().mean() * 100), 1)}
            for c in df.columns}

def stats(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return None
    return {k: round(float(v), 4) for k, v in
            {"min": x.min(), "p5": np.percentile(x, 5), "mediana": np.median(x),
             "p95": np.percentile(x, 95), "max": x.max()}.items()}

def voltas_validas(laps, ses):
    m = pd.Series(True, index=laps.index)
    motivos = {}
    def excl(nome, cond):
        cond = cond.fillna(False).astype(bool) & m
        motivos[nome] = int(cond.sum())
        m.loc[cond] = False
    if "FastF1Generated" in laps: excl("gerada_fastf1", laps["FastF1Generated"])
    if "Deleted" in laps: excl("anulada", laps["Deleted"])
    excl("entrada_boxes", laps["PitInTime"].notna())
    excl("saida_boxes", laps["PitOutTime"].notna())
    if "TrackStatus" in laps:
        excl("pista_nao_verde", laps["TrackStatus"].astype(str).str.strip() != "1")
    if "IsAccurate" in laps: excl("nao_sincronizada", ~laps["IsAccurate"].fillna(False).astype(bool))
    excl("sem_tempo", laps["LapTime"].isna())
    if ses.upper().startswith("Q") or ses.upper() in ("SQ", "SS"):
        lt = laps["LapTime"].dt.total_seconds()
        melhor = lt.groupby(laps["Driver"]).transform("min")
        excl("acima_107pct", lt > 1.07 * melhor)
    return m, motivos

for spec in sessoes:
    ano, gp, ses = [x.strip() for x in spec.split(",")]
    chave = re.sub(r"[^A-Za-z0-9]+", "_", f"{ano}_{gp}_{ses}").strip("_")
    print(f"\n=== {ano} {gp} {ses} ===", flush=True)
    t0 = time.time()
    try:
        s = fastf1.get_session(int(ano), gp, ses)
        s.load(laps=True, telemetry=True, weather=False, messages=True)
    except Exception as e:
        print(f"FALHA ao carregar: {type(e).__name__}: {e}")
        continue
    laps = s.laps
    if laps is None or len(laps) == 0:
        print("FALHA: sem voltas (login F1 TV? sessão ainda não disputada?)")
        continue
    pasta = os.path.join(CACHE, "tabelas", chave)
    os.makedirs(pasta, exist_ok=True)
    perfil = {"sessao": {"ano": int(ano), "gp": str(s.event["EventName"]), "nome": s.name,
                         "data": str(s.date), "pilotos": len(s.drivers), "voltas": len(laps),
                         "fastf1": fastf1.__version__, "segundos_a_carregar": round(time.time() - t0)}}

    # --- voltas
    validas, motivos = voltas_validas(laps, ses)
    perfil["laps"] = {"colunas": resumo_colunas(laps), "exclusoes_por_motivo": motivos,
                      "validas_total": int(validas.sum()),
                      "validas_por_piloto": {k: int(v) for k, v in validas.groupby(laps["Driver"]).sum().items()},
                      "compostos": {str(k): int(v) for k, v in laps["Compound"].value_counts(dropna=False).items()}}
    lp = pd.DataFrame(laps).assign(Valida=validas.values)
    ficheiros = {"laps": guardar(lp, pasta, "laps")}

    # --- telemetria do carro e posição (sessão inteira, por piloto)
    car_all, pos_all, dt_car, dt_pos = [], [], [], []
    for num in s.drivers:
        drv = s.get_driver(num)["Abbreviation"]
        if num in s.car_data:
            c = pd.DataFrame(s.car_data[num]).assign(Driver=drv)
            car_all.append(c)
            dt_car.extend(np.diff(c["SessionTime"].dt.total_seconds().to_numpy()))
        if num in s.pos_data:
            q = pd.DataFrame(s.pos_data[num]).assign(Driver=drv)
            pos_all.append(q)
            dt_pos.extend(np.diff(q["SessionTime"].dt.total_seconds().to_numpy()))
    car = pd.concat(car_all, ignore_index=True) if car_all else pd.DataFrame()
    pos = pd.concat(pos_all, ignore_index=True) if pos_all else pd.DataFrame()
    dt_car = np.array(dt_car); dt_car = dt_car[(dt_car > 0) & (dt_car < 5)]
    dt_pos = np.array(dt_pos); dt_pos = dt_pos[(dt_pos > 0) & (dt_pos < 5)]
    perfil["car_data"] = {
        "linhas": len(car), "colunas": resumo_colunas(car),
        "intervalo_s": stats(dt_car), "hz_mediana": round(1 / float(np.median(dt_car)), 2) if len(dt_car) else None,
        "throttle_acima_100": int((car.get("Throttle", pd.Series(dtype=float)) > 100).sum()),
        "brake_valores": sorted(map(str, car["Brake"].dropna().unique()))[:10] if "Brake" in car else None,
        "ngear_valores": sorted(map(int, car["nGear"].dropna().unique())) if "nGear" in car else None,
        "drs_valores": sorted(map(int, car["DRS"].dropna().unique()))[:20] if "DRS" in car else None,
        "source_valores": sorted(map(str, car["Source"].dropna().unique())) if "Source" in car else None}
    perfil["pos_data"] = {"linhas": len(pos), "colunas": resumo_colunas(pos),
                          "intervalo_s": stats(dt_pos),
                          "hz_mediana": round(1 / float(np.median(dt_pos)), 2) if len(dt_pos) else None}
    if len(car): ficheiros["car_data"] = guardar(car, pasta, "car_data")
    if len(pos): ficheiros["pos_data"] = guardar(pos, pasta, "pos_data")
    if s.results is not None and len(s.results):
        ficheiros["results"] = guardar(pd.DataFrame(s.results), pasta, "results")

    # --- circuito e distância
    info = s.get_circuit_info()
    if info is not None:
        perfil["circuito"] = {"curvas": len(info.corners), "colunas_curvas": list(info.corners.columns),
                              "rotacao": float(info.rotation)}
        ficheiros["curvas"] = guardar(info.corners, pasta, "curvas")
    else:
        perfil["circuito"] = None
    dist, incert = [], []
    for drv in laps["Driver"].unique():
        try:
            v = laps.pick_drivers(drv).pick_fastest()
            cd = v.get_car_data().add_distance()
        except Exception:
            continue
        dist.append(float(cd["Distance"].max()))
        t = cd["Time"].dt.total_seconds().to_numpy()
        passo = np.diff(cd["Distance"].to_numpy())          # metros entre amostras
        vel = cd["Speed"].to_numpy()[1:]
        incert.append({"lenta": float(np.median(passo[vel < 150])) if (vel < 150).any() else np.nan,
                       "rapida": float(np.median(passo[vel > 250])) if (vel > 250).any() else np.nan})
    perfil["distancia"] = {
        "comprimento_volta_m": stats(dist),
        "desvio_entre_pilotos_m": round(float(np.max(dist) - np.min(dist)), 1) if dist else None,
        "metros_entre_amostras_curva_lenta": stats([x["lenta"] for x in incert]),
        "metros_entre_amostras_reta": stats([x["rapida"] for x in incert])}
    perfil["ficheiros"] = ficheiros
    perfil["formato_ficheiros"] = FMT

    out = os.path.join(CACHE, "perfil", f"{chave}.json")
    json.dump(perfil, open(out, "w"), ensure_ascii=False, indent=1, default=str)
    print(f"OK: {perfil['sessao']['voltas']} voltas ({perfil['laps']['validas_total']} válidas), "
          f"car_data {perfil['car_data']['hz_mediana']} Hz, pos_data {perfil['pos_data']['hz_mediana']} Hz, "
          f"{perfil['circuito']['curvas'] if perfil['circuito'] else 0} curvas -> {os.path.relpath(out, RAIZ)}")

print(f"\nFicheiros em formato {FMT}. Perfis em cache/perfil/.")
```
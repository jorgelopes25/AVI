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

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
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
    """Regras de validade do m2 5.3: uma única cópia, em analise.py."""
    import analise
    return analise.voltas_validas(laps, ses)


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
    try:
        info = s.get_circuit_info()
    except Exception as e:
        print(f"AVISO: informação do circuito indisponível: {type(e).__name__}: {e}")
        info = None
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

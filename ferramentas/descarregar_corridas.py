"""Descarrega para ./cache/tabelas as corridas (sessão R) de uma ou mais épocas.

Uso:  python ferramentas/descarregar_corridas.py 2024 2025 2026
Cada corrida fica em cache/tabelas/<ano>_<gp>_R/ com laps, car_data, pos_data, results e curvas.
Corridas já descarregadas (laps existe) são saltadas. Falhas ficam em cache/corridas_falhas.txt.
"""
import os, re, sys, time
import pandas as pd
import fastf1

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CACHE = os.path.join(RAIZ, "cache")
os.makedirs(os.path.join(CACHE, "fastf1"), exist_ok=True)
os.makedirs(os.path.join(CACHE, "tabelas"), exist_ok=True)
fastf1.Cache.enable_cache(os.path.join(CACHE, "fastf1"))
fastf1.set_log_level("ERROR")

try:
    import pyarrow  # noqa: F401
    FMT = "parquet"
except ImportError:
    FMT = "csv.gz"


def guardar(df, pasta, nome):
    df = pd.DataFrame(df).copy()
    for c in df.columns:
        if pd.api.types.is_timedelta64_dtype(df[c]):
            df[c] = df[c].dt.total_seconds()
    caminho = os.path.join(pasta, f"{nome}.{FMT}")
    if FMT == "parquet":
        df.to_parquet(caminho, index=False)
    else:
        df.to_csv(caminho, index=False, compression="gzip")


def descarregar(ano, ronda, gp):
    pasta = os.path.join(CACHE, "tabelas", re.sub(r"[^A-Za-z0-9]+", "_", f"{ano}_{gp}_R").strip("_"))
    if os.path.exists(os.path.join(pasta, f"laps.{FMT}")):
        return "saltada (já na cache)"
    s = fastf1.get_session(ano, ronda, "R")
    s.load(laps=True, telemetry=True, weather=False, messages=False)
    if s.laps is None or len(s.laps) == 0:
        raise RuntimeError("sem voltas")
    os.makedirs(pasta, exist_ok=True)
    guardar(s.laps, pasta, "laps")
    car = [pd.DataFrame(s.car_data[n]).assign(Driver=s.get_driver(n)["Abbreviation"])
           for n in s.drivers if n in s.car_data]
    pos = [pd.DataFrame(s.pos_data[n]).assign(Driver=s.get_driver(n)["Abbreviation"])
           for n in s.drivers if n in s.pos_data]
    if car: guardar(pd.concat(car, ignore_index=True), pasta, "car_data")
    if pos: guardar(pd.concat(pos, ignore_index=True), pasta, "pos_data")
    if s.results is not None and len(s.results):
        guardar(s.results, pasta, "results")
    try:
        info = s.get_circuit_info()
        if info is not None:
            guardar(info.corners, pasta, "curvas")
    except Exception as e:  # o circuito falha em algumas corridas; não invalida a corrida
        return f"ok, sem curvas ({type(e).__name__})"
    return "ok"


def main(anos):
    falhas = os.path.join(CACHE, "corridas_falhas.txt")
    for ano in anos:
        calendario = fastf1.get_event_schedule(ano, include_testing=False)
        for _, ev in calendario.iterrows():
            ronda, gp = int(ev["RoundNumber"]), str(ev["EventName"])
            t0 = time.time()
            try:
                estado = descarregar(ano, ronda, gp)
            except Exception as e:
                estado = f"FALHA {type(e).__name__}: {str(e)[:200]}"
                with open(falhas, "a") as f:
                    f.write(f"{ano} R{ronda} {gp}: {estado}\n")
            print(f"{ano} R{ronda:02d} {gp}: {estado} ({time.time() - t0:.0f} s)", flush=True)


if __name__ == "__main__":
    anos = [int(a) for a in sys.argv[1:]] or [2024, 2025, 2026]
    main(anos)
    print("Concluído. Formato:", FMT)

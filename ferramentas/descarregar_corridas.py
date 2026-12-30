"""Descarrega sessões do FastF1 para ./cache/tabelas, de onde a app as lê.

Uso:  python ferramentas/descarregar_corridas.py 2026 --gp Monaco --sessoes Q R     um Grande Prémio
      python ferramentas/descarregar_corridas.py 2024 2025 2026                     todas as corridas dessas épocas
Cada sessão fica em cache/tabelas/<ano>_<gp>_<sessão>/ com laps, car_data, pos_data, results e curvas.
Sessões já descarregadas são saltadas. Falhas ficam em cache/corridas_falhas.txt.
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import analise  # noqa: E402
from formato_dados import existe  # noqa: E402

FALHAS = os.path.join(analise.CACHE, "corridas_falhas.txt")


def descarregar(ano: int, ronda: int, gp: str, sessao: str) -> str:
    pasta = os.path.join(analise.CACHE, "tabelas", analise.nome_pasta(ano, gp, sessao))
    if existe(pasta, "laps") and existe(pasta, "pos_data"):
        return "saltada (já na cache)"
    analise.descarregar(ano, ronda, sessao, pasta)
    return "ok" if existe(pasta, "curvas") else "ok, sem curvas oficiais"


def main(anos: list[int], gp: str | None, sessoes: list[str]) -> int:
    fastf1 = analise.abrir_fastf1()
    fastf1.set_log_level("ERROR")
    n_falhas = 0
    for ano in anos:
        eventos = [fastf1.get_event(ano, gp)] if gp else [e for _, e in fastf1.get_event_schedule(ano, include_testing=False).iterrows()]
        for ev in eventos:
            for sessao in sessoes:
                nome, t0 = f"{ano} R{int(ev['RoundNumber']):02d} {ev['EventName']} {sessao}", time.time()
                try:
                    estado = descarregar(ano, int(ev["RoundNumber"]), str(ev["EventName"]), sessao)
                except Exception as e:                       # uma sessão que falha não para as outras
                    estado, n_falhas = f"FALHA {type(e).__name__}: {str(e)[:200]}", n_falhas + 1
                    with open(FALHAS, "a", encoding="utf-8") as f:
                        f.write(f"{nome}: {estado}\n")
                print(f"{nome}: {estado} ({time.time() - t0:.0f} s)", flush=True)
    return n_falhas


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("anos", nargs="*", type=int, default=[2024, 2025, 2026])
    p.add_argument("--gp", help="só este Grande Prémio, por exemplo Monaco")
    p.add_argument("--sessoes", nargs="+", default=["R"], choices=["Q", "R", "S", "SQ"])
    a = p.parse_args()
    sys.exit(1 if main(a.anos, a.gp, a.sessoes) else 0)

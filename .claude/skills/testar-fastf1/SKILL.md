---
name: testar-fastf1
description: Testa se o acesso ao FastF1 está a funcionar (Python, instalação, login F1 TV, download de uma sessão, telemetria e curvas) e diz o que corrigir. Usar quando o FastF1 falha ou depois de ativar a subscrição F1 TV.
---

# Testar o acesso ao FastF1

Objetivo: verificar, passo a passo, se esta máquina consegue pedir dados à F1 através do FastF1 e, se não conseguir, dizer exatamente porquê e o que fazer. Não alteres o código do projeto.

## Regras de segurança

- Nunca peças, escrevas nem guardes o email ou a palavra-passe da F1 TV, nem os passes em variáveis de ambiente.
- O login é interativo e é o utilizador que o faz no próprio terminal: `python -m fastf1 auth f1tv --authenticate`. Tu só verificas o estado.

## Passos

1. **Ambiente Python.** Na pasta do projeto, se existir `.venv`, usa `.venv/bin/python` (no Windows, `.venv\Scripts\python.exe`) em todos os comandos. Se não existir, procura `python3.13`, `python3.12`, `python3.11` ou `python3.10`, por esta ordem. Se só houver Python 3.9 ou anterior, pára e explica que é preciso instalar o Python 3.12 (python.org) e criar o ambiente com `python3.12 -m venv .venv`.
2. **Instalação.** Se `import fastf1` falhar, instala com `<python> -m pip install -U fastf1` e diz que o fizeste.
3. **Script de teste.** Escreve o script abaixo num ficheiro temporário (por exemplo `/tmp/teste_fastf1.py`), sem o alterar, e corre-o:
   `<python> /tmp/teste_fastf1.py`
   Por omissão testa a qualificação do Mónaco 2026 com uma cache nova e vazia, para garantir que o pedido vai mesmo ao servidor. Se o utilizador indicar outra sessão, usa `--ano`, `--gp`, `--sessao` e `--piloto`. Para guardar os dados no projeto, usa `--cache cache`.
   O primeiro download pode demorar um a dois minutos; não interrompas.
4. **Se a autenticação falhar** (401, 403, `F1AuthError`, "auth", "token", ou zero voltas carregadas):
   - diz ao utilizador para correr no terminal dele `<python> -m fastf1 auth f1tv --authenticate` e concluir o login no browser ou no terminal;
   - lembra que a conta tem de ter um plano F1 TV Access ou superior ativo e que a subscrição pode demorar alguns minutos a ficar ativa depois do pagamento;
   - depois de ele confirmar, corre o script outra vez.
5. **Outros erros:** limite de pedidos → esperar alguns minutos; rede ou SSL → verificar a ligação e a VPN; sessão inexistente → sugerir uma sessão já disputada.

## Resposta ao utilizador

Curta, em português de Portugal:
- uma linha com o veredicto: **a funcionar** ou **não está a funcionar**;
- as linhas OK/FALHA do script, tal como saíram;
- se falhou, o passo exato a fazer a seguir, num só comando;
- lembra que o token de login expira ao fim de cerca de quatro dias e que, para a demonstração, devem descarregar as sessões para a pasta `cache` do projeto antes do dia.

## Script

```python
"""Testa o acesso aos dados da F1 através do FastF1 (login F1 TV, download, telemetria)."""
import argparse, os, subprocess, sys, tempfile, time

p = argparse.ArgumentParser()
p.add_argument("--ano", type=int, default=2026)
p.add_argument("--gp", default="Monaco")
p.add_argument("--sessao", default="Q")
p.add_argument("--piloto", default=None, help="código de 3 letras; por omissão o 1.º classificado")
p.add_argument("--cache", default=None, help="pasta de cache; por omissão uma pasta nova e vazia")
a = p.parse_args()

def linha(ok, txt):
    print(("OK   " if ok else "FALHA") + " | " + txt, flush=True)

# 1. Python
v = sys.version_info
linha(v >= (3, 10), f"Python {v.major}.{v.minor}.{v.micro} ({sys.executable})")
if v < (3, 10):
    sys.exit("O FastF1 atual exige Python 3.10 ou mais recente.")

# 2. FastF1 instalado
try:
    import fastf1
    import numpy as np
except ImportError as e:
    linha(False, f"Falta instalar: {e.name}  ->  pip install -U fastf1")
    sys.exit(1)
linha(True, f"FastF1 {fastf1.__version__}")

# 3. Estado do login F1 TV
r = subprocess.run([sys.executable, "-m", "fastf1", "auth", "f1tv", "--status"],
                   capture_output=True, text=True)
estado = (r.stdout + r.stderr).strip()
print("     | estado do login:", estado.replace("\n", " / ")[:400] or "(sem resposta)")

# 4. Pedido real ao servidor (cache vazia, para não ler dados antigos)
cache = a.cache or tempfile.mkdtemp(prefix="fastf1_teste_")
os.makedirs(cache, exist_ok=True)
fastf1.Cache.enable_cache(cache)
print(f"     | cache: {cache}")
t0 = time.time()
try:
    s = fastf1.get_session(a.ano, a.gp, a.sessao)
    print(f"     | sessão: {s.event['EventName']} {a.ano} · {s.name}")
    s.load(laps=True, telemetry=True, weather=False, messages=True)
except Exception as e:
    txt = f"{type(e).__name__}: {e}"
    linha(False, "erro ao carregar a sessão -> " + txt[:300])
    low = txt.lower()
    if any(k in low for k in ("401", "403", "auth", "unauthor", "token", "login")):
        print("     | DIAGNÓSTICO: problema de autenticação. Corre no teu terminal:"
              "  python -m fastf1 auth f1tv --authenticate")
    elif "ratelimit" in low or "rate limit" in low:
        print("     | DIAGNÓSTICO: limite de pedidos atingido; espera alguns minutos.")
    elif any(k in low for k in ("connection", "timeout", "resolve", "ssl")):
        print("     | DIAGNÓSTICO: problema de rede ou SSL.")
    sys.exit(1)

laps = s.laps
n = 0 if laps is None else len(laps)
linha(n > 0, f"voltas carregadas: {n}  ({time.time()-t0:.0f} s)")
if n == 0:
    print("     | DIAGNÓSTICO: o pedido não devolveu voltas. Se houve avisos de 401/403 acima,"
          " é o login F1 TV: python -m fastf1 auth f1tv --authenticate")
    sys.exit(1)

# 5. Telemetria de uma volta
drv = a.piloto
if not drv:
    drv = str(s.results.iloc[0]["Abbreviation"]) if s.results is not None and len(s.results) else str(laps["Driver"].iloc[0])
try:
    volta = laps.pick_drivers(drv).pick_fastest()
    car = volta.get_car_data().add_distance()
    dt = np.median(np.diff(car["Time"].dt.total_seconds().to_numpy()))
    hz = 1 / dt
    linha(len(car) > 50, f"telemetria de {drv}: {len(car)} amostras, {hz:.1f} Hz, "
          f"{car['Distance'].max():.0f} m, volta {volta['LapTime']}")
except Exception as e:
    linha(False, f"telemetria: {type(e).__name__}: {e}"[:300])
    sys.exit(1)

# 6. Informação do circuito e colunas usadas pelo projeto
info = s.get_circuit_info()
linha(info is not None and len(info.corners) > 0,
      f"curvas do circuito: {0 if info is None else len(info.corners)}")
falta = [c for c in ("Deleted", "FastF1Generated", "IsAccurate", "PitInTime", "PitOutTime",
                     "TrackStatus", "Compound", "TyreLife") if c not in laps.columns]
linha(not falta, "colunas das voltas" + (f" em falta: {falta}" if falta else " completas"))
print("RESULTADO: o acesso ao FastF1 está a funcionar." if not falta else
      "RESULTADO: acesso a funcionar, mas faltam colunas (ver acima).")
```
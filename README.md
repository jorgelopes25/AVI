# Comparação de dois pilotos de F1

App que compara a telemetria de dois pilotos na mesma sessão, com dados do FastF1: onde se perde tempo, porquê, se a diferença se repete e o que experimentar. Protótipo do m3 de Apresentação e Visualização de Informação (MEGSI, Universidade do Minho, 2026/27), do Grupo 5 do TP1.

![Prioridades para o debrief, com o circuito e a contribuição de cada curva ao lado](docs/imagens/prioridades.png)

## Abrir

Com o [Docker Desktop](https://www.docker.com/products/docker-desktop/) aberto, corre na pasta do projeto:

```
docker compose up --build
```

Depois abre http://localhost:8050. Para parar, Ctrl+C no terminal. A primeira vez precisa de internet; nas seguintes basta `docker compose up`.

Sem Docker, com o Python 3.14:

| Windows | Mac |
|---|---|
| `py -3.14 -m venv .venv` | `python3.14 -m venv .venv` |
| `.venv\Scripts\python -m pip install -r requirements.txt` | `.venv/bin/python -m pip install -r requirements.txt` |
| `.venv\Scripts\python app.py` | `.venv/bin/python app.py` |

## Dados

Os dados não estão no Git. Para usar sessões já descarregadas, copia a pasta `cache/tabelas` de outro computador. Sem nenhuma, a app abre com dados ilustrativos.

Para descarregar uma sessão é preciso uma subscrição da F1 TV. O login faz-se no terminal e dura cerca de quatro dias:

```
docker compose run --rm app python -m fastf1 auth f1tv --authenticate
docker compose run --rm app python ferramentas/descarregar_corridas.py 2026 --gp Monaco --sessoes Q R
```

No fim, recarrega a página.

## Testes

```
docker compose run --rm app pytest
```

## Estrutura

| | |
|---|---|
| `app.py`, `vistas.py`, `assets/` | página, gráficos e aspeto |
| `analise.py`, `distancia.py`, `formato_dados.py` | cálculo |
| `config.py` | limiares e cores |
| `ferramentas/` | descarregar sessões e calibrar |
| `tests/` | testes automáticos |
| `docs/` | [o que foi feito no m3](docs/trabalho_m3.md), [medições](docs/calibracao.md), [formato dos dados](docs/formato_dados.md) e [rascunho do relatório](docs/relatorio_m3_rascunho.docx) |

# Comparação de dois pilotos de F1

Protótipo do m3 de Apresentação e Visualização de Informação (Grupo 5, TP1). Compara a telemetria de dois pilotos na mesma sessão, com dados do FastF1: onde se perde tempo, porquê, se a diferença é consistente e o que experimentar.

![Prioridades para o debrief, com o circuito e a contribuição de cada curva ao lado](docs/imagens/prioridades.png)

## Abrir com Docker (igual em Windows e Mac)

1. Instala e abre o [Docker Desktop](https://www.docker.com/products/docker-desktop/).
2. Abre um terminal na pasta do projeto (no Windows, botão direito na pasta e "Abrir no Terminal") e corre `docker compose up --build`. A primeira vez precisa de internet e demora alguns minutos.
3. Abre http://localhost:8050. Para parar, Ctrl+C no terminal.

Nas vezes seguintes basta `docker compose up`, que já não precisa de internet. Depois de mudar o código, volta a usar `--build`.

## Abrir sem Docker

Precisa do Python 3.14.

| Windows | Mac |
|---|---|
| `py -3.14 -m venv .venv` | `python3.14 -m venv .venv` |
| `.venv\Scripts\python -m pip install -r requirements.txt` | `.venv/bin/python -m pip install -r requirements.txt` |
| `.venv\Scripts\python app.py` | `.venv/bin/python app.py` |

## Dados

Cada sessão é uma pasta em `cache/tabelas`. Os dados não vão para o Git: para os levar para outro computador, copia a pasta `cache/tabelas`. Sem nenhuma sessão, a app cria duas com dados ilustrativos.

Para descarregar mais sessões, faz primeiro o login da F1 TV, que dura cerca de quatro dias. O email e a palavra-passe escrevem-se só no terminal.

```
docker compose run --rm app python -m fastf1 auth f1tv --authenticate
docker compose run --rm app python ferramentas/descarregar_corridas.py 2026 --gp Monaco --sessoes Q R
```

As sessões novas aparecem na lista quando se recarrega a página. Sem Docker, os comandos são os mesmos a partir de `python`.

## Testes

`docker compose run --rm app pytest`

## Ficheiros

| Ficheiro | O que tem |
|---|---|
| `app.py`, `vistas.py`, `assets/` | a página e os filtros; os gráficos; o aspeto, as animações e as letras |
| `analise.py`, `distancia.py`, `formato_dados.py` | o cálculo: voltas válidas, distância na pista, curvas, fases, padrões e recomendações |
| `config.py` | todos os limiares e as cores |
| `ferramentas/` | descarregar sessões, gerar os dados ilustrativos e calibrar |
| `tests/` | testes automáticos |
| `docs/trabalho_m3.md` | tudo o que foi feito no m3, a ligação ao m2 e o que ficou por fazer |
| `docs/calibracao.md`, `docs/formato_dados.md` | as medições e o formato das tabelas |
| `Dockerfile`, `compose.yaml` | a app em Docker |

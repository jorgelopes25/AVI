---
name: planner
description: Cria um plano detalhado, em Python, para realizar uma tarefa de desenvolvimento de um artefacto de visualização (vista, gráfico, dashboard, tratamento de dados), com os ficheiros a criar, passos, critérios de aceitação e as boas práticas de visualização. Usar quando o utilizador descreve uma tarefa e pede um plano antes de programar.
---

# Planner: plano detalhado para uma tarefa de visualização em Python

Objetivo: transformar a descrição de uma tarefa num plano que qualquer elemento do grupo (ou um agente) consiga executar sem voltar a perguntar, com ficheiros, funções, dados, passos, testes e critérios de "feito". Esta skill **só planeia**: não escreve código nem cria ficheiros de código. O único ficheiro que cria é o próprio plano.

## 1. Recolher contexto (antes de planear)

1. Lê a descrição da tarefa que o utilizador deu. Se faltar algo que muda o plano (que vista, que dados, para que persona, prazo), faz no máximo 2 perguntas curtas; se não for decisivo, assume e escreve a suposição no plano.
2. Lê o que existir no projeto, sem alterar nada:
   - estrutura de pastas (`ls`, `find . -maxdepth 2 -name "*.py"`);
   - `docs/formato_dados.md` e `formato_dados.py` (formato de dados combinado), se existirem;
   - código existente relevante (por exemplo `analise.py`, `vistas_*.py`, `app.py`, `graficos_telemetria.py`) para reutilizar funções em vez de as duplicar;
   - o relatório do m2 (`AVI_M2_TP1_G5Relatorio*.pdf`), se existir: as secções 5.1 a 5.8 definem atributos, tarefas T1–T5, tratamento, gráficos escolhidos e rejeitados, filtros, interação, paleta e decisões por persona. O plano tem de respeitar essas decisões; se a tarefa as contrariar, assinala-o.
   - `requirements.txt` ou `pyproject.toml`, para saber que bibliotecas já estão em uso.

## 2. Escrever o plano

Guarda o plano completo e detalhado num ficheiro Markdown na pasta `plans/` da raiz do projeto (cria-a se não existir):

- o nome do ficheiro descreve a tarefa: 3 a 6 palavras-chave em minúsculas, sem acentos, separadas por hífens, por exemplo `plans/vista-v2-pequenos-multiplos-fases.md` ou `plans/cartoes-prioridade-v4.md`;
- se já existir um ficheiro com esse nome, não o substituas: acrescenta `-v2`, `-v3`, …;
- no topo do ficheiro, põe o título da tarefa, a data e a descrição original da tarefa, tal como o utilizador a escreveu.

O plano tem estas secções, por esta ordem:

1. **Tarefa e objetivo** — uma frase sobre o que fica feito e para quê.
2. **Ligação ao relatório** — que vista (V1–V5), tarefa (T1–T5), persona e decisão apoiada esta tarefa concretiza, citando a secção do m2. Isto é a "articulação" que o m3 avalia: cada decisão do plano deve apontar para uma decisão do m2.
3. **Suposições e perguntas em aberto.**
4. **Dados de entrada e saída** — tabelas e colunas usadas (do formato combinado), unidades, e o que a função devolve. Se a tarefa precisar de colunas que o formato ainda não tem, lista-as como alteração necessária ao formato.
5. **Ficheiros a criar ou alterar** — caminho, propósito e funções públicas com assinatura e type hints, por exemplo `vistas_exploracao.py: fig_v2(analise: Analise, curva: str) -> go.Figure`. Inclui sempre o ficheiro de testes correspondente em `tests/`.
6. **Passos de implementação** — numerados, pequenos (cada um verificável em menos de uma hora), cada um com o resultado esperado.
7. **Boas práticas de visualização aplicadas** — a checklist da secção 3, só com os pontos que se aplicam, cada um traduzido numa regra concreta para esta tarefa.
8. **Boas práticas de código** — a checklist da secção 4, aplicada.
9. **Testes e critérios de aceitação** — testes automáticos (pytest) e verificações visuais, com valores ou condições concretas.
10. **Evidência de maturidade** — que evidência esta tarefa produz para o nível TRL / Anexo IV (por exemplo: teste que passa com dados reais = TRL 4; funciona em 3 sessões e casos difíceis = TRL 5; usada por um utilizador representativo = TRL 6).
11. **Riscos e alternativas** — o que pode correr mal, plano B, e alternativas rejeitadas com motivo.
12. **Estimativa e dependências** — horas por passo e de que outras tarefas depende.

## 3. Checklist de boas práticas de visualização

Aplica as que forem relevantes e justifica cada uma numa linha:

- **Tarefa primeiro:** o gráfico responde a uma pergunta de uma persona (Brehmer e Munzner, 2013); se não responder a nenhuma, não entra.
- **Codificação pela precisão perceptiva** (Cleveland e McGill, 1984): o que se compara vai em posição numa escala comum; depois comprimento; cor e área só para categorias ou contexto. Nada de gráficos circulares, 3D ou eixos duplos.
- **Atributos e tipos** (Mazza, 2009): quantitativos por posição, ordinais por ordem ou número escrito, categóricos por cor ou agrupamento, binários como faixa.
- **Poucos atributos por vista:** decompor em vistas bivariadas ou trivariadas e pequenos múltiplos com eixo partilhado (Tufte, 2001), em vez de uma vista que mostra tudo.
- **Rácio dados-tinta** (Tufte): sem grelhas pesadas, molduras, sombras ou fundos; legendas diretas junto das linhas em vez de caixas de legenda quando possível.
- **Pré-atenção** (Ware, 2004): a cor forte só para o que o utilizador tem de encontrar primeiro; o resto a cinzento.
- **Paleta do projeto e acessibilidade:** azul `#2A78D6` referência/ganho, laranja `#EB6834` comparado/perda, cinzento `#A7A59C` n.c./incerteza, areia `#F1EFE8` fundos de fase, grafite `#1F1F1D` texto. Escala divergente com cinzento ao centro; nunca arco-íris (Kirk, 2012). A cor nunca é o único canal: juntar tracejado, símbolo ou texto ("n.c."). Valores escritos a grafite. Verificar daltonismo (deuteranopia e protanopia).
- **Escalas honestas:** barras começam em zero; eixos com unidades (s, m, km/h, %); casas decimais coerentes com a incerteza; mesma escala quando se comparam painéis.
- **Incerteza visível:** mostrar amostras reais ou intervalos; marcar o que é não conclusivo; mostrar o número de voltas junto de cada conclusão.
- **Interação** (Shneiderman, 1996; Spence, 2007): visão geral primeiro, depois zoom e filtro, detalhe a pedido; ligação entre vistas com a seleção destacada de forma persistente; valores por omissão que dão uma primeira resposta sem configurar nada.
- **Texto:** títulos que dizem a conclusão ou a pergunta, rótulos curtos e horizontais, tooltips com valor, unidade e incerteza.
- **Animação** só como complemento para apresentar, nunca para analisar (Robertson et al., 2008).

## 4. Checklist de boas práticas de código (Python)

- Stack do projeto: Python ≥ 3.10, `pandas`, `numpy`, `fastf1` (dados), `plotly` (gráficos), `dash` (aplicação), `pytest` (testes). Não introduzir bibliotecas novas sem justificar no plano.
- Separar camadas: carregamento (FastF1 + cache) → tratamento (funções puras sobre DataFrames) → figuras (funções que recebem dados e devolvem `go.Figure`) → aplicação (callbacks Dash). Uma figura nunca vai buscar dados à API.
- Funções pequenas, com type hints e docstring curta; sem estado global; constantes (cores, limiares) num único módulo, por exemplo `config.py`.
- Dados reais sempre a partir de `cache/` (modo offline possível); nunca credenciais no código.
- Unidades explícitas nos nomes das colunas ou no esquema (`_s`, `_m`, `_kmh`).
- Testes com dados ilustrativos pequenos e com uma sessão real em cache; tolerâncias numéricas explícitas.
- Desempenho: operações vetorizadas; nada de recalcular a análise dentro de um callback se puder ser guardada.
- Cada ficheiro corre isolado (`if __name__ == "__main__":` com um exemplo) para facilitar a verificação.

## 5. Resposta ao utilizador

No chat, apenas:
- o caminho do ficheiro criado em `plans/`;
- 3 a 5 linhas: objetivo, ficheiros principais, número de passos e estimativa total;
- suposições feitas e perguntas em aberto, se houver.

Não colas o plano inteiro no chat.
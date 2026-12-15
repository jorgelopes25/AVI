---
name: executar-plano
description: Executa, passo a passo, um plano criado pela skill planner (ficheiro em plans/), implementando o código Python, testando cada passo, verificando as figuras e registando o progresso no próprio plano. Usar quando o utilizador pede para implementar ou executar um plano.
---

# Executar um plano da pasta plans/

Objetivo: implementar exatamente o que o plano descreve, com o mesmo rigor com que foi planeado: passo a passo, com testes, verificação visual das figuras e um registo do que foi feito, para servir de evidência no relatório do m3.

## 1. Escolher e ler o plano

1. Se o utilizador indicar um ficheiro ou uma tarefa, usa o plano correspondente em `plans/`. Se não indicar, lista `plans/*.md` e usa o mais recente; diz qual escolheste. Se a pasta não existir ou estiver vazia, pára e sugere correr primeiro `/planner`.
2. Lê o plano inteiro antes de mexer em qualquer ficheiro: objetivo, ligação ao relatório, suposições, dados, ficheiros, passos, boas práticas, testes, critérios de aceitação, riscos.
3. Se o plano tiver perguntas em aberto que bloqueiem a implementação, faz essas perguntas ao utilizador antes de começar (no máximo 3). As que não bloqueiam ficam com a suposição escrita no plano.

## 2. Verificar pré-requisitos

- Ambiente: usa `.venv/bin/python` se existir (Windows: `.venv\Scripts\python.exe`); senão `python3.12`/`python3.11`/`python3.10`. Confirma Python ≥ 3.10.
- Bibliotecas listadas no plano: instala só as que faltarem (`<python> -m pip install …`) e acrescenta-as ao `requirements.txt` se o projeto o tiver.
- Dados: confirma que as sessões necessárias estão em `cache/` e que o formato combinado (`formato_dados.py`, `docs/formato_dados.md`) tem as colunas que o plano usa. Se faltarem dados, sugere `/dados-fastf1`; se o login falhar, sugere `/testar-fastf1`. Nunca peças nem escrevas credenciais.
- Dependências de outras tarefas: se o plano depende de código que ainda não existe, implementa contra os dados ilustrativos (`carregar_sintetico` de `graficos_telemetria.py`, se existir) e regista isso.

## 3. Executar passo a passo

Cria uma lista de tarefas (TaskCreate/TodoWrite, se disponível) com um item por passo do plano. Para cada passo, por ordem:

1. Marca o passo como em curso.
2. Implementa só o que o passo pede, nos ficheiros que o plano indica, com as assinaturas e type hints do plano. Reutiliza funções existentes em vez de as duplicar.
3. Aplica as boas práticas que o plano lista para este passo. As de visualização incluem sempre: o que se compara em posição numa escala comum; a paleta do projeto (azul `#2A78D6` referência/ganho, laranja `#EB6834` comparado/perda, cinzento `#A7A59C` n.c./incerteza, areia `#F1EFE8` fases, grafite `#1F1F1D` texto e valores); a cor nunca como único canal; eixos com unidades; incerteza e número de voltas visíveis; sem 3D, circulares, arco-íris ou eixos duplos. As de código: camadas separadas (dados → tratamento → figuras → aplicação), funções puras, constantes num só módulo, dados a partir de `cache/`.
4. Verifica o resultado esperado do passo:
   - código: corre os testes do passo (`<python> -m pytest tests/<ficheiro> -q`) e o exemplo `if __name__ == "__main__":` do ficheiro;
   - figura: exporta para PNG (`fig.write_image`, que precisa de `kaleido`; se não houver, instala-o) e **abre a imagem para a ver**. Confirma cores, unidades, rótulos legíveis, nada sobreposto ou cortado, e que a figura responde à pergunta da persona indicada no plano;
   - aplicação Dash: arranca o servidor em segundo plano, confirma que responde (`curl` ao endereço local) e que os callbacks não dão erro na consola; depois pára-o.
5. Se o passo falhar, corrige e volta a verificar. Se ao fim de 3 tentativas continuar a falhar, pára, explica o problema e pergunta como seguir.
6. Marca o passo como feito.

## 4. Regras durante a execução

- Não alteres ficheiros que o plano não menciona, exceto `requirements.txt` e o próprio plano. Se for preciso, explica porquê antes de o fazer.
- Se a implementação mostrar que o plano está errado ou que contraria o relatório do m2 (por exemplo, uma regra de fases ou de consistência diferente), não improvises: pára, descreve a divergência e pergunta qual a decisão. Divergências pequenas e óbvias (um nome de coluna, um import) corrige e regista.
- Não faças commits nem push, a não ser que o utilizador peça.
- Não alteres o relatório nem o texto dos documentos do grupo.

## 5. Registar no plano

No fim do ficheiro do plano, acrescenta (ou atualiza) uma secção `## Registo de execução` com:

- data;
- estado de cada passo (feito / com alterações / não feito) e uma linha sobre o que foi feito;
- ficheiros criados ou alterados;
- resultados dos testes (quantos passaram, comando usado);
- figuras geradas (caminhos dos PNG, guardados em `plans/figuras/<nome-do-plano>/`);
- desvios em relação ao plano e porquê;
- critérios de aceitação: cumprido ou não, um a um;
- evidência de maturidade produzida (TRL / Anexo IV), tal como o plano a definiu;
- o que fica por fazer.

## 6. Verificação final

- Corre todos os testes do projeto (`<python> -m pytest -q`) e confirma que nada que já passava deixou de passar.
- Confirma, critério a critério, os critérios de aceitação do plano.

## 7. Resposta ao utilizador

Curta, em português de Portugal:
- plano executado e veredicto (concluído / concluído com desvios / parado no passo N);
- ficheiros criados ou alterados;
- resultado dos testes;
- desvios e decisões que precisam do utilizador;
- onde está o registo (`plans/<ficheiro>.md`, secção "Registo de execução").
---
name: avi-contexto-relatorio
description: Carrega em silêncio, no chat atual, o contexto do projeto de AVI (telemetria F1, FastF1) a partir do relatório AVI_M2_TP1_G5Relatorio.docx.pdf. Usar no início de uma sessão de trabalho no projeto AVI.
---

# Carregar o contexto do projeto AVI (sem resumo no chat)

Objetivo: pôr o conteúdo completo do relatório m2 do Grupo 5 (TP1) no contexto desta conversa, para que o trabalho seguinte (protótipo, relatório m3, apresentação) parta dele. O utilizador não quer resumo nem explicações no chat: o contexto fica nos resultados das ferramentas, não na tua resposta.

## Passos

1. Encontra o ficheiro, sem comentar:
   - `find . -maxdepth 4 -iname "AVI_M2_TP1_G5Relatorio*.pdf" 2>/dev/null`
   - se não aparecer: o mesmo em `~/Downloads`, `~/Desktop` e `~/Documents`;
   - se houver vários, usa o mais recente (`ls -t`).
2. Lê o relatório inteiro com a ferramenta Read, por blocos de páginas (`pages: "1-10"`, `"11-20"`, … até ao fim), incluindo referências e anexos, para que o texto e as figuras fiquem no contexto. Se a Read falhar, usa `pdftotext -layout ficheiro.pdf -` (ou `pypdf`).
3. Não escrevas resumo, listas, análise nem texto entre as chamadas às ferramentas.
4. A tua única resposta final é uma linha:
   `Contexto AVI carregado (<nome do ficheiro>, <n.º> páginas).`
   Se o ficheiro não existir, a única resposta é:
   `Não encontrei AVI_M2_TP1_G5Relatorio.docx.pdf. Indica o caminho.`

## Como usar este contexto depois

Nas mensagens seguintes, responde a partir do relatório lido e destas regras, sem as repetir ao utilizador:

- Usa só o que está no relatório; se algo não constar, diz que não consta. Cita a página quando for útil.
- Os valores dos gráficos do Anexo B vêm de dados ilustrativos.
- As fases das curvas são delimitadas pelos pontos de cada piloto (decisão do grupo, com custo assumido no relatório).
- Se o relatório e o código divergirem, mostra a diferença e pergunta qual vale.

## Contexto fixo do m3 (DUC 2026/27)

- Defesa a 5 de janeiro de 2027 (aula TP, semana 15): apresentação pública com demonstração num computador do grupo; relatório no Moodle até 24 h depois.
- Relatório final: Arial 9, espaçamento simples, texto corrido, sem capa nem índice; corpo com 25 a 35 páginas (anexos não contam; o que passar da página 35 não é avaliado); integra m1, m2 e m3.
- Requisito mínimo: o protótipo tem de executar integralmente.
- Critérios: maturidade tecnológica; análise crítica e articulação m2 → protótipo (correspondência explícita e verificável); enquadramento bibliográfico; relatório final; apresentação; uso de IAG.
- Maturidade: declarar o nível do Anexo IV do DUC (1–5) com justificação, evidências, fatores limitantes e o que faltaria para subir. Referência complementar: escala TRL da UE.
  - TRL 3 ≈ Anexo IV nível 2: script com dados ilustrativos.
  - TRL 4 ≈ nível 3: app Dash com V1–V5 ligadas, dados reais do FastF1, testes (delta vs tempos oficiais por setor; fases somam o segmento).
  - TRL 5 ≈ nível 4: estável em vários circuitos e sessões, casos difíceis, limiares calibrados com dados reais.
  - TRL 6 ≈ nível 5: utilizadores representativos (pilotos de sim racing) num cenário real; corre noutro computador sem ajuda.
  - TRL 7–9 fora do alcance (exigiriam uma equipa e um debrief reais).
  - Meta do grupo: TRL 5 com evidência parcial de TRL 6.
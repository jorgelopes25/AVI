# O que foi feito no m3

Registo do trabalho da branch `alteracoes-goncalo`, a 31/12/2026: a app, o cálculo que a alimenta, as diferenças face ao m2, os testes e o uso de IA. Serviu de base ao rascunho do relatório final ([relatorio_m3_rascunho.docx](relatorio_m3_rascunho.docx)), também escrito com IA e por rever pelo grupo. Os números são do GP de Itália de 2024, salvo indicação, e as medições completas estão em [calibracao.md](calibracao.md).

- [Resumo](#resumo)
- [A app](#a-app)
- [Aspeto e animações](#aspeto-e-animações)
- [Do m2 à app](#do-m2-à-app)
- [O que mudou no cálculo](#o-que-mudou-no-cálculo)
- [Como se escolhe a recomendação](#como-se-escolhe-a-recomendação)
- [O que mudou nas vistas](#o-que-mudou-nas-vistas)
- [Docker](#docker)
- [Testes e verificações](#testes-e-verificações)
- [Uso de IA](#uso-de-ia)
- [Maturidade do protótipo](#maturidade-do-protótipo)
- [Limites](#limites)
- [O que falta](#o-que-falta)
- [Ficheiros](#ficheiros)

## Resumo

- **A app está completa e corre com dados reais.** Tem as cinco vistas do m2, ligadas entre si, e compara dois pilotos de cada vez.
- **Os cartões seguem o formato do m2:** curva, fase, ação com valor, tempo potencial e confiança.
- **O aspeto e as animações foram feitos de propósito para este tema.** Os carros desenham o circuito e, no guia e nos cartões, o troço da curva sai da pista.
- **O cálculo foi revisto.** Face aos tempos oficiais de setor, o erro desceu de cerca de 0,05 s para 0,02 s.
- **As regras foram calibradas com dados reais, como o m2 previa.** Duas mudaram, a do padrão e a das fases, e o grupo tem de as confirmar.
- **Corre em Docker**, com as mesmas versões em Windows e em Mac, e sem internet depois da primeira vez.
- **Falta** correr com sessões de 2026, confirmar as duas regras que mudaram e escrever as partes do relatório que dependem do grupo.

## A app

O painel da esquerda está sempre à vista. Escolhe-se aí a sessão, se contam todas as voltas ou só a melhor, e os filtros. No circuito, o anel de cada curva diz se o piloto comparado perde (laranja), ganha (azul) ou se não é conclusivo (cinzento); as barras dizem quanto. Escolher uma curva no circuito, nas barras, num gráfico ou num cartão muda todas as vistas.

No topo estão os dois pilotos e três indicadores: a diferença de tempo, as curvas com padrão e as voltas comparadas. Os separadores seguem os passos do m2: primeiro explorar (panorama, detalhe, consistência), depois agir (prioridades, guia). Por omissão, a app abre no panorama da sessão mais recente e compara o primeiro da sessão com o companheiro de equipa.

### Panorama da volta (V1)

![Diferença de tempo acumulada](imagens/panorama.png)

A diferença acumulada ao longo da volta, com a margem de erro em cada ponto. Onde a linha sobe, o piloto comparado perde tempo.

### Detalhe da curva (V2)

![Canais, fases e métricas de uma curva](imagens/detalhe.png)

Os canais alinhados pela distância, com as amostras reais marcadas. Por cima, o atraso a formar-se na curva. Ao lado, a perda por fase e as métricas dos dois pilotos.

### Consistência (V3)

![Um ponto por volta e o ritmo ao longo da sessão](imagens/consistencia.png)

Um ponto por volta em cada curva, com a mediana, a margem de erro e o número de voltas no mesmo sentido. Na corrida aparece também o ritmo: cheias, as voltas comparadas; vazias, as que ficaram de fora.

### Prioridades (V4)

![Três cartões de prioridade](imagens/prioridades.png)

Um cartão por padrão de perda, do maior para o menor. Cada um tem o desenho da curva com a fase a laranja, a ação, o tempo potencial e um retângulo por volta comparada, a laranja nas voltas em que se perde tempo. Os botões abrem o detalhe e a consistência dessa curva. "Guardar em PDF" imprime os cartões para o debrief.

Na qualificação, o cartão diz também se o padrão se repete na corrida:

![Cartão da qualificação, confirmado na corrida](imagens/qualificacao.png)

### Guia de referência (V5)

![Traçado da curva, ficha e halteres](imagens/guia.png)

Onde cada piloto trava, passa no apex e acelera a fundo, a ficha com os valores a praticar e o gráfico de halteres com as três métricas em todas as curvas. Se a curva não passou o filtro de consistência, o título tem "n.c.".

## Aspeto e animações

A página é grafite, como o asfalto, e os gráficos são folhas brancas pousadas nela. O branco marca sempre o que está escolhido: o troço da pista, o separador e o cartão. Os pilotos estão em dois lugares de uma grelha de partida e os indicadores numa placa como a que as equipas mostram na reta da meta.

As animações mostram o que mudou. O m2 (5.6) já avisava que a cegueira à mudança pode esconder a atualização de uma vista.

| Quando | O que se mexe | O que mostra |
|---|---|---|
| Abre-se o guia ou as prioridades | o troço da curva sai do circuito e pousa no desenho da curva | a que sítio da pista corresponde o desenho |
| Muda a curva, um piloto ou um filtro | pontos, barras e cartões vão do valor antigo para o novo | o que mudou, e em que sentido |
| Abre-se uma sessão | os dois carros dão uma volta e desenham o circuito | a ordem das curvas |
| O cálculo demora | os números antigos esbatem-se e os carros andam às voltas | o que se vê ainda é do par anterior |
| Carrega-se em ▶ | os carros repetem a volta em cerca de 10 s ou, no detalhe e no guia, a curva em tempo real | onde um se atrasa em relação ao outro |

- **O rato lê os gráficos de forma contínua.** No panorama e no detalhe, uma linha segue o rato e mostra os valores também entre duas amostras, lidos nas linhas desenhadas; os pontos continuam a marcar as amostras reais. No detalhe, a caixa fica ao lado dos canais, para não os tapar.
- **Nada depende da animação para ser lido.** Quando ela acaba, os valores estão escritos e parados.
- **As animações são curtas.** Passar de uma vista para outra leva menos de um segundo, e um clique a meio interrompe o movimento.
- **A repetição só corre a pedido.** O m2 (5.4) aceitou-a apenas como complemento opcional, porque a animação serve mais para apresentar do que para analisar (Robertson et al., 2008).
- **A app respeita quem não quer movimento.** Com a opção de reduzir o movimento ligada no sistema, as vistas aparecem sem nada a deslocar-se.

Em duas experiências, Heer e Robertson (2007) concluíram que as transições animadas podem melhorar muito a leitura do que muda entre gráficos.

Heer, J., e Robertson, G. (2007). Animated transitions in statistical data graphics. *IEEE Transactions on Visualization and Computer Graphics*, 13(6), 1240–1247. https://doi.org/10.1109/TVCG.2007.70539

## Do m2 à app

| m2 | Na app | Estado |
|---|---|---|
| V1-A, diferença acumulada | Panorama da volta | feito, com a margem de erro |
| V1-B, barras por curva | painel da esquerda | feito; na corrida mostram a mediana, com a melhor volta como opção (5.4) |
| Traçado como contexto (5.6) | painel da esquerda | feito; não se pinta pela diferença, como o m2 decidiu (V1-E) |
| V2-A, canais alinhados pela distância | Detalhe da curva | feito, com a V2-C (diferença dentro da curva) como primeiro painel, hipótese que o m2 deixou em aberto |
| V2-B, perda por fase | Detalhe da curva | feito |
| Métricas por curva (5.3) | Detalhe da curva | feito; acrescentadas as velocidades à chegada e à saída |
| V3-A, pontos por volta | Consistência | feito; na corrida, cada ponto é a diferença entre os dois nessa volta |
| V3-F, ritmo ao longo da sessão | Consistência, na corrida | feito |
| V4-A, cartões de prioridade | Prioridades | feito, com exportação em PDF |
| V5-A, guia sobre o traçado e ficha | Guia de referência | feito, ampliado na curva escolhida |
| V5-B, halteres | Guia de referência | feito |
| Repetição animada (5.4) | botão ▶ | feito, como complemento opcional |
| Recomendar um padrão da qualificação só se se repetir na corrida (5.3) | cartões da qualificação | feito em parte: o cartão aparece sempre e diz se está confirmado na corrida |
| Filtros (5.5) | painel da esquerda | feito, menos incluir à mão uma volta que as regras excluíram |
| Só padrões por omissão (5.5) | filtro "Mostrar só os padrões" | mudou: por omissão veem-se todas as curvas |
| Limiar de consistência ajustável (5.6) | Filtros | feito |
| Curva selecionada em todas as vistas (5.6) | todas | feito |
| Paleta e símbolos (5.7) | todas | feito; a página é grafite e os gráficos têm fundo branco |
| Alternativas a comparar: V1-C, V3-C, V3-D | – | não feito |
| Percursos por persona (4) | – | não entram: há um só percurso, e cada persona abre os separadores de que precisa |

## O que mudou no cálculo

| | m2 | App | Razão |
|---|---|---|---|
| Voltas comparadas na corrida | mesmo composto, pneus de idade parecida | o mesmo, e a volta n de um contra a volta n do outro | na mesma volta os dois levam quase o mesmo combustível; sem isto, as duas metades da corrida do mesmo piloto davam padrões entre si |
| Regra do padrão | 70 % das voltas no mesmo sentido; mediana maior do que a variação do piloto e do que a incerteza da amostragem | 70 % das voltas no mesmo sentido; mediana maior do que a sua margem de erro e do que 0,03 s | ver abaixo |
| Fases | entre os pontos de cada piloto | no mesmo troço para os dois, marcado pelos pontos da referência | ver abaixo |
| Distância na volta | velocidade integrada | posição e velocidade juntas | o m2 previa a mudança se o erro face aos setores fosse grande; chegava a 1,39 s (Itália 2026) e é agora de cerca de 0,02 s |
| Segmentos | posição das curvas no FastF1 | zonas de travagem da volta mais rápida da sessão | só 18 % a 53 % dessas posições ficam a menos de 20 m do apex (sessões de 2026); servem para dar o nome às curvas |
| Incerteza de cada ponto | 12 m em curva lenta, 20 m em curva rápida | 7 m | medido nas sessões de 2026: 6,7 a 7,5 m em curva lenta |

### Regra do padrão e fases: a confirmar pelo grupo

O m2 apresentou os limiares como propostas a calibrar com dados (5.3). Foi o que se fez, e duas regras não resistiram.

**Regra do padrão.** O m2 já receava que a regra fosse permissiva com poucas voltas e cega com muitas. Os dados confirmam as duas coisas:

- Com 5 voltas, 11,5 % das curvas davam um padrão sem haver diferença nenhuma. Com a regra nova são 1,3 %.
- Na corrida, a regra do m2 só encontra padrões em RIC/TSU, que não se podem comparar: TSU abandonou na volta 7, e as suas cinco voltas com o depósito cheio eram comparadas com as 50 de RIC. Nos cinco pares que se podem comparar não encontra nenhum, e sem padrões não há cartões. A regra nova encontra 11.

O m2 rejeitou testes estatísticos por haver poucas voltas e por serem difíceis de comunicar. A margem de erro alarga sozinha quando há poucas voltas e lê-se em segundos.

**Fases.** O m2 preferiu os pontos de cada piloto e assumiu o custo: quem trava mais tarde parece perder tempo na aproximação. Com dados reais, as diferenças por fase somam 0,43 s medidas assim e 0,11 s no mesmo troço. O custo é cerca de quatro vezes maior do que a diferença a medir. Os pontos de cada piloto continuam à vista nos canais, nas métricas e no guia.

Para voltar às regras do m2, mudam-se duas linhas no `config.py`. O ± passa então a ser o limite da regra do m2, e a expressão "margem de erro" tem de sair das vistas.

    REGRA_PADRAO = "m2"
    FRONTEIRAS_FASES = "piloto"

### Erros corrigidos na primeira versão do cálculo

- A análise falhava quando nenhum dos dois pilotos tinha a volta mais rápida da sessão.
- As voltas de um piloto comparavam-se só com a melhor volta do outro, que ficava em vantagem. Agora comparam-se medianas ou, na corrida, volta a volta.
- O ponto mais lento da curva 6 era a saída da curva anterior. A fronteira entre curvas mudou e o apex passou de cerca de 2200 m para cerca de 2530 m.
- Um toque no travão a meio de uma chicane contava como início da travagem. Agora conta a travagem que mais reduz a velocidade.
- O travão e a mudança vinham sempre da amostra seguinte. Agora vêm da mais próxima.
- Uma sessão sem curvas oficiais, como a corrida do Mónaco de 2026, usa as de outra sessão do mesmo Grande Prémio.

## Como se escolhe a recomendação

O m2 (secção 6) reconhecia que a regra das ações era frágil: dava frases genéricas, como "rever o apex", e podia culpar a métrica errada. A regra nova funciona assim:

1. Só contam as diferenças de condução que custam tempo, passam a margem de erro e têm pelo menos 7 m ou 2 km/h, que é o que a telemetria distingue.
2. Contam primeiro as que pesam na fase onde mais se perde.
3. Entre essas, conta o que o piloto faz (travar, velocidade mínima, acelerar) antes do que daí resulta (velocidade à chegada e à saída).
4. Se ainda houver várias, fica a mais clara face à margem de erro. A fase do cartão é a dessa métrica, como no m2.

| O piloto comparado | Fase | Ação |
|---|---|---|
| trava mais cedo | Travagem | Atrasar o início da travagem ~10 m |
| leva menos velocidade ao apex | Apex | Levar mais ~4 km/h no apex |
| acelera a fundo mais tarde | Saída | Voltar ao acelerador máximo ~15 m mais cedo |
| chega mais devagar e já saiu mais devagar da curva anterior | Aproximação | Sair com mais ~5 km/h da curva 6 |
| chega mais devagar, sem essa razão | Aproximação | Ver a velocidade em reta: menos ~3 km/h à chegada |
| sai mais devagar, sem outra causa | Saída | Sair da curva com mais ~4 km/h |
| não tem nenhuma diferença clara | a fase onde mais perde | Comparar os canais (diferença sem métrica dominante) |

Quando a perda vem da reta, o cartão não dá um conselho de condução: pode vir do carro, da asa móvel ou do cone de ar.

A recomendação é uma hipótese a experimentar: mostra o que acompanha a perda, sem provar a causa. A decisão é do perito.

## O que mudou nas vistas

- **As curvas não conclusivas aparecem por omissão**, a cinzento e com "n.c.". Assim vê-se o que ficou de fora, e o m2 (5.8) diz que excluir uma curva é tão importante como incluí-la. O slide 8 da apresentação do m2 já as mostrava a cinzento.
- **Só gráficos, indicadores e cartões.** A app não tem textos explicativos: as explicações ficam para o relatório.
- **Três cartões à vista**, os outros recolhidos: a analista leva duas ou três prioridades ao debrief (5.8).
- **Distâncias contadas a partir do apex da referência, para os dois pilotos.** Contadas a partir do apex de cada um, quem trava no mesmo sítio e tem o apex mais à frente parecia travar mais cedo.
- **A mudança é a mais usada por cada piloto no apex.** Somar a diferença mediana à da referência, como se faz com os metros e os km/h, podia dar uma mudança que não é a habitual do piloto.
- **A velocidade à chegada é a mais alta antes de travar**, para não depender do sítio onde cada um trava.
- **A volta desenhada nos canais é a mais parecida com as medianas**, para não mostrar uma volta fora do normal.
- **A página é grafite**, cor que o m2 (5.7) guardava para o texto. Nos gráficos os valores continuam a grafite sobre branco; no painel e no topo estão a branco. Aí, o cinzento das curvas não conclusivas lê-se melhor: o contraste passa de 2,5:1, limite que o m2 assumiu, para 6,7:1. Nos gráficos continua a ser de 2,5:1, e por isso a marca "n.c." é precisa.
- **As cinco vistas cabem num portátil** (medido a 1440 × 790 e a 1536 × 730), sem deslocar a página, que o m2 (5.6) queria evitar.
- **As curvas têm o número oficial** (C7, C4-C5). Os nomes, como "Lesmo 2", só existem para Monza e acrescentam-se em `NOMES_CURVAS`, no `config.py`.

## Docker

O grupo tem computadores Windows e Mac, e a demonstração deve ser num MacBook. O contentor leva o Python e as bibliotecas nas versões testadas, por isso a app corre da mesma forma em todos. Os comandos estão no [README](../README.md).

- Depois de construída, a app abre sem internet.
- A app só aceita ligações do próprio computador.
- Os dados ficam na pasta `cache`, fora do Git e da imagem. Sem nenhuma sessão, a app abre com dados ilustrativos.
- O login da F1 TV fica guardado no Docker, fora da pasta do projeto.
- `python app.py` continua a funcionar sem Docker.

## Testes e verificações

| O que se verificou | Resultado |
|---|---|
| Testes automáticos, com Monza 2024 e dados ilustrativos | 81 passam; 48 ficam por correr, porque precisam das sessões de 2026, e 4 não se aplicam |
| Tempo calculado em cada setor face ao oficial (927 voltas) | desvio-padrão de 0,02 s; 95 % das voltas até 0,04 s |
| Soma das fases e das curvas face ao tempo oficial da volta | igual, por construção: a telemetria é acertada pela hora oficial de passagem na meta |
| Diferenças postas de propósito nos dados ilustrativos | encontradas na curva e no sentido certos |
| Falsos padrões | 1,3 % com 5 voltas; 0,6 % a 2,4 % na comparação volta a volta |
| A app em Docker e fora dele | as cinco vistas são iguais, na corrida e na qualificação (capturas comparadas) |
| Mac com Apple Silicon | a imagem constrói-se e os testes passam em emulação; falta experimentar num Mac |
| Sem internet | a app arranca num contentor sem rede e não faz pedidos para fora do computador |
| Uso no browser | filtros, rato, teclado, cartões, troca de pilotos, repetição e PDF funcionam sem erros, em ecrãs de 800 a 1920 px de largura |
| Animações | vistas fotograma a fotograma; cliques seguidos, sem esperar pelo fim, deixam a app num estado certo |
| Rapidez, no computador onde foi feita | uma vista nova aparece até 0,2 s depois do clique; trocar os pilotos leva até 0,4 s e um par ainda não analisado até 1,5 s |
| Casos difíceis | com pneus diferentes ou o mesmo piloto dos dois lados, a app avisa; com poucas voltas, marca as curvas como não conclusivas |

## Uso de IA

A app e o cálculo desta branch foram feitos com o Claude Code (modelo Claude Opus 5.6), com as skills frontend-design e dataviz para o aspeto e as cores, e choreograph e emil-design-eng para as animações. Este registo foi escrito pela própria ferramenta, por isso o grupo tem de o confirmar.

O m2 declarou o nível 3 da dimensão C do DUC. O nível 4 pede que os contributos da IA sejam confrontados com evidência e critérios definidos, e a coluna "Como se verificou" serve para o mostrar.

| Objetivo | O que a IA fez ou propôs | Como se verificou | Decisão |
|---|---|---|---|
| Rever o cálculo antes de desenhar | encontrou os erros listados acima | testes automáticos | corrigidos, por rever pelo grupo |
| Situar melhor cada amostra na pista | juntar a posição com a velocidade | tempos oficiais de setor: o erro desceu de 0,05 s para 0,02 s | usado |
| Separar padrões de ruído | comparar volta a volta, com margem de erro | voltas do mesmo piloto divididas ao acaso: 1,3 % de falsos padrões, contra 11,5 % | por confirmar pelo grupo |
| Dizer em que fase se perde | medir as fases no mesmo troço | soma das diferenças: 0,11 s, contra 0,43 s | por confirmar pelo grupo, que a rejeitou no m2 |
| Recomendar uma ação | regras que ligam a condução a uma ação com valor | cartões comparados com os dados de cada curva; testes com casos de resposta conhecida | as recomendações ficam (Gonçalo) |
| Construir a app | código das cinco vistas, dos testes e do Docker | testes; uso no browser em vários ecrãs | só dois pilotos, sem percursos por persona e sem textos explicativos (Gonçalo) |
| Dar destaque ao que importa | disposição, letra e hierarquia, com a paleta do m2 | capturas de cada vista; cores verificadas para daltonismo | mostrar a informação e apoiar a decisão dos peritos (Gonçalo) |
| Animar a app e dar-lhe um aspeto próprio | o troço da curva que sai da pista, os carros e a repetição | cada passagem vista fotograma a fotograma; cliques seguidos; movimento reduzido | animações fluidas e um aspeto diferente (pedido do Gonçalo) |

O que foi rejeitado ou corrigido mostra como as propostas foram postas à prova:

- **Baixar só a incerteza na regra do padrão.** Foi a primeira proposta da IA. Dava cerca de 20 % de falsos padrões com cinco voltas e foi abandonada.
- **Explicações e factos na app.** A IA acrescentou textos ao lado dos gráficos e dos cartões. O Gonçalo mandou tirá-los, para a app ficar como o grupo a definiu no m2.
- **Pintar o circuito pela diferença de tempo.** Era uma ideia para o novo aspeto, mas o m2 já a tinha rejeitado (V1-E). O circuito ficou só como contexto.
- **Linhas a transformarem-se nos gráficos.** Ao abrir o panorama, o detalhe e a consistência, a linha da pista ou os retângulos dos cartões voavam até ao gráfico. O Gonçalo mandou tirar esse movimento, e essas vistas aparecem agora já desenhadas.
- **Uma explicação errada para números certos.** A IA atribuiu aos pneus os três padrões de RIC/TSU e escreveu-o nestes documentos. Só ao voltar aos dados se viu que TSU tinha abandonado na volta 7 e que os padrões se mantinham com pneus parecidos ([calibracao.md](calibracao.md#que-padrões-dá-cada-regra)).
- **Um conselho sem apoio nos dados.** O cartão mandava VER melhorar a saída da curva 11 para chegar mais depressa à curva 1, mas VER já saía dela cerca de 9 km/h mais depressa do que PER. Agora a app verifica a curva anterior antes de o dizer.
- **Recomendações com diferenças pequenas de mais.** Bastavam 5 m ou 1 km/h, menos do que a telemetria distingue. Agora são precisos 7 m ou 2 km/h.
- **Uma volta de exemplo fora do normal.** A app desenhava a segunda volta, com o depósito cheio. Agora escolhe a mais parecida com as medianas.
- **A mudança errada na tabela.** Somava a diferença mediana à mudança da referência: com LEC como referência, indicava a 5.ª a ALO nas curvas 8 a 10, que ele fez em 4.ª em 18 de 28 voltas. Agora mostra a mais usada por cada um.

Os quatro últimos pareciam corretos no ecrã, e o erro só apareceu ao comparar com os dados.

Outros dois defeitos foram encontrados pelo Gonçalo ao usar a app, depois de os testes passarem:

- **Gráficos a mudar de tamanho.** Ao abrir a consistência, apareciam com a altura errada e só depois se ajustavam. Agora abrem logo no tamanho certo, o que foi confirmado fotograma a fotograma.
- **A caixa do rato no detalhe.** Tapava os gráficos, saltava de amostra em amostra e por vezes desaparecia. Foi substituída pela leitura contínua, e os valores foram comparados com as amostras.

A IA também não conhece a opinião do grupo nem a experiência de um piloto.

No m2, os retratos das personas foram feitos com a IA do Canva. A secção 8 desse relatório diz que o Claude foi a única ferramenta usada, o que o rascunho do m3 já corrige (2.5).

## Maturidade do protótipo

O DUC pede que o grupo declare um nível (Anexo IV, dimensão B) e o justifique. Proposta, para o grupo decidir:

- **Nível 3, solução demonstrável e integrada: demonstrado.** Dados reais, cálculo, cinco vistas ligadas e exportação funcionam na mesma app.
- **Nível 4, solução integrada e estável: quase.** Há testes automáticos, casos difíceis tratados, o mesmo resultado dentro e fora do Docker e limites medidos. Falta ver a app estável noutros circuitos, que é o critério que o grupo fixou para este nível: esta versão só correu com Monza. As sessões de 2026 permitem verificá-lo.
- **Nível 5, solução consolidada: não.** Pedia a app usada por pilotos ou analistas, em condições próximas das reais.

## Limites

- Não separa o piloto do carro, mesmo entre companheiros de equipa: a afinação pode ser diferente.
- Na corrida de Monza, cinco dos dez pares de companheiros não têm comparação, porque os pneus tinham composto ou idade diferente em quase todas as voltas em comum.
- Os padrões perto da margem de erro são frágeis. Em VER/PER, tirar duas voltas baixa-os de quatro para dois.
- Na qualificação há uma a sete voltas por piloto, e quase nada é conclusivo.
- Foi calibrada com um só evento.
- A passagem das referências para o simulador continua por verificar.

## O que falta

1. **Confirmar a regra do padrão e as fases**, ou voltar às do m2.
2. **Descarregar sessões de 2026**, com o login da F1 TV (comandos no [README](../README.md)). Aparecem sozinhas na app. Depois, repetir as medições:

        python ferramentas/calibrar_regra.py 2026_Japanese_Grand_Prix_R
        python formato_dados.py

3. **Avaliação.** Os testes com pilotos de sim racing, prometidos no m2 (secção 7), não se fizeram nem se vão fazer. O rascunho já o diz (8.6), e falta o grupo escrever a razão. O grupo deve também repetir na app os três percursos descritos em 8.5. A revisão heurística não precisa de participantes e ainda se pode fazer.
4. **Experimentar no computador da demonstração**, com a pasta `cache/tabelas` copiada para lá.
5. **Rever o rascunho do relatório.** Já corrige os erros do m1 e do m2 (2.5): a incerteza de 12 m, as 15.000 voltas por piloto, a OpenF1 como fonte única, o âmbito até 2025 e o Claude como única ferramenta de IA. Falta o grupo:
   - escrever as três partes a amarelo: o feedback da aula de 15/12 (tabela 9), a razão de não haver avaliação (8.6) e o uso de IA de cada elemento (11.1);
   - responder aos oito comentários e, no fim, apagar os comentários e o amarelo.
6. **Escrever a parte do grupo no uso de IA (11.1):** que ferramentas usou cada um, para quê, o que rejeitou, e que papel teve a IA na primeira versão do cálculo (15/12).
7. **Confirmar os níveis propostos no rascunho:** 3 para o protótipo (secção 10) e 4 para o uso de IA (11.4).

## Ficheiros

| | Ficheiros |
|---|---|
| Criados | `app.py`, `vistas.py`, `assets/` (aspeto, animações e letras), `ferramentas/calibrar_regra.py`, `ferramentas/gerar_ilustrativo.py`, `tests/test_app.py`, `tests/test_regra.py`, `pytest.ini`, `requirements.txt`, `Dockerfile`, `compose.yaml`, `.dockerignore`, `README.md`, este documento, o rascunho do relatório e as imagens |
| Alterados | `analise.py`, `config.py`, `distancia.py`, `formato_dados.py`, `ferramentas/descarregar_corridas.py`, `tests/conftest.py`, `tests/test_analise.py`, `docs/calibracao.md`, `docs/formato_dados.md`, `plans/carregar-sessao-analise-fastf1.md` |
| Sem alterações | `ferramentas/calibrar_limiares.py`, `ferramentas/perfil_fastf1.py`, `.claude/skills/`, o relatório m2 |

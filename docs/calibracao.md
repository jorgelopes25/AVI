# Calibração e medições

Gerado pela execução do plano `plans/carregar-sessao-analise-fastf1.md`.

As partes "Amostragem" e "Calibração dos limiares" são de 15/12/2026, com as três sessões de 2026 e a primeira versão do cálculo. O alinhamento, as fases e a regra do padrão mudaram depois. As contagens de padrões dessas tabelas já não são as da app: ver [Regra do padrão, fases e erro do cálculo (m3)](#regra-do-padrão-fases-e-erro-do-cálculo-m3).

## Amostragem (passo 3)

Medido com `ferramentas/perfil_fastf1.py` (FastF1 3.10.0), sobre a cache.

| Sessão | car_data (Hz) | pos_data (Hz) | Metros entre amostras, curva lenta (mediana) | Metros entre amostras, reta (mediana) | Comprimento da volta (mediana, m) | Desvio entre pilotos (m) |
|---|---|---|---|---|---|---|
| Mónaco 2026, Q | 4,17 | 4,17 | 6,67 | 18,47 | 3267,9 | 58,8 |
| Itália 2026, Q | 4,17 | 4,17 | 7,00 | 21,10 | 5760,4 | 283,6 |
| Japão 2026, R | 4,17 | 4,17 | 7,45 | 20,03 | 5750,0 | 269,6 |

Leitura: a frequência confirma o "cerca de 4 Hz" do m2. A incerteza por ponto está entre 6,7 e 7,5 m em curva lenta e entre 18 e 21 m em reta. O m2 diz "12 m" para a curva lenta: o valor medido é cerca de metade (ver plano, secção 2).

## Calibração dos limiares (passo 13)

Gerado por `ferramentas/calibrar_limiares.py`.

## Limiar de 107 % (validade das voltas)

| Sessão | Limiar | Voltas válidas | Excluídas pelo 107 % | Padrões (de 0,70) |
|---|---|---|---|---|
| qualificacao | 1.05 | 131 | 140 | 2 de 10 |
| qualificacao | 1.07 | 135 | 136 | 1 de 10 |
| qualificacao | 1.10 | 159 | 112 | 1 de 10 |
| corrida | 1.05 | 888 | 0 | 0 de 8 |
| corrida | 1.07 | 888 | 0 | 0 de 8 |
| corrida | 1.10 | 888 | 0 | 0 de 8 |
| circuito_rapido | 1.05 | 97 | 6 | 3 de 6 |
| circuito_rapido | 1.07 | 98 | 5 | 3 de 6 |
| circuito_rapido | 1.10 | 99 | 4 | 3 de 6 |

## Limiar de consistência (70 %)

| Sessão | Limiar | Padrões | Curvas que mudam face a 0,70 |
|---|---|---|---|
| qualificacao | 0.60 | 1 de 10 | 0 |
| qualificacao | 0.70 | 1 de 10 | 0 |
| qualificacao | 0.80 | 1 de 10 | 0 |
| corrida | 0.60 | 0 de 8 | 0 |
| corrida | 0.70 | 0 de 8 | 0 |
| corrida | 0.80 | 0 de 8 | 0 |
| circuito_rapido | 0.60 | 3 de 6 | 0 |
| circuito_rapido | 0.70 | 3 de 6 | 0 |
| circuito_rapido | 0.80 | 3 de 6 | 0 |

Leitura:
- **107 %:** na qualificação, o limiar muda o número de voltas válidas (131 a 159 conforme o limiar). A diferença entre 1,05 e 1,10 são 28 voltas no Mónaco. O limiar de 1,07 mantém-se, porque é o do m2 e não há razão medida para o mudar.
- **70 %:** nenhuma curva muda de estado entre 0,60 e 0,80, nas três sessões. A fração de voltas com o mesmo sinal não é o critério que decide: o que decide é a comparação da mediana com a variabilidade do comparado. Com 5 a 9 voltas por piloto na qualificação, a fração assume poucos valores possíveis, e por isso o limiar quase não muda o resultado.
- **Corrida:** nenhuma curva é padrão, em nenhum limiar. A variabilidade das voltas (cerca de 0,2 s) é maior do que a diferença mediana (cerca de 0,1 s) entre os dois pilotos analisados. Este é um resultado, não um erro de calibração.
- O que mudou com a calibração: nada no valor de 70 %; o limiar de 107 % fica confirmado. Recomenda-se rever a regra de variabilidade antes de confiar nos padrões da corrida.

## Regra do padrão, fases e erro do cálculo (m3)

Medido a 30/12/2026 com o GP de Itália de 2024, a única sessão real em cache no computador onde a app foi feita. Os pares são os companheiros de equipa. Falta repetir com as sessões de 2026 antes de fechar o relatório (cerca de 30 s por sessão):

    python ferramentas/calibrar_regra.py 2026_Japanese_Grand_Prix_R

As duas regras comparadas:
- **Regra do m2 (5.3):** a diferença tem o mesmo sentido em 70 % das voltas, e a mediana é maior do que a variação entre voltas do piloto e do que a incerteza da amostragem. Está medida como foi programada, com todas as voltas válidas, exceto num ponto: a referência é a mediana das voltas do piloto, e não a melhor volta dele, que o punha em vantagem. O m2 já pedia pneus parecidos na corrida, mas essa condição não estava aplicada.
- **Regra do m3:** o mesmo sentido em 70 % das voltas, e a mediana é maior do que a sua margem de erro e do que 0,03 s. Na corrida, a volta 10 de um compara-se com a volta 10 do outro, só com o mesmo composto e pneus com até 5 voltas de diferença.

### Que padrões dá cada regra

Corrida:

| Par (referência, comparado) | Voltas comparáveis | Padrões, regra do m2 | Padrões, regra do m3 |
|---|---|---|---|
| GAS, OCO | 0 de 46 | – | – |
| STR, ALO | 0 de 42 | – | – |
| SAI, LEC | 46 de 48 | – | C1-C3 −0,05 s, C4-C5 −0,07 s, C6 −0,06 s |
| HUL, MAG | 3 de 45 | – | – |
| BOT, ZHO | 0 de 47 | – | – |
| NOR, PIA | 26 de 44 | – | C6 −0,10 s, C7 −0,06 s, C11 +0,05 s |
| HAM, RUS | 40 de 44 | – | – |
| RIC, TSU | 0 de 5 | C1-C3 +0,79 s, C6 +0,35 s, C7 +0,22 s | – |
| VER, PER | 30 de 45 | – | C1-C3 −0,10 s, C4-C5 +0,06 s, C7 +0,07 s, C11 +0,06 s |
| COL, ALB | 49 de 49 | – | C1-C3 −0,15 s |
| **Total** | | **3** | **11** |

Com menos de cinco voltas comparáveis (`VOLTAS_MIN`), a regra do m3 não procura padrões, e a app diz porquê. Acontece em cinco dos dez pares.

Com a regra do m2, só RIC/TSU dá padrões, e estes dois não se podem comparar. TSU abandonou na volta 7, e as suas cinco voltas válidas (2 a 6, com o depósito cheio) eram comparadas com as 50 de RIC. A causa não são os pneus: só com as dez voltas de RIC em pneus parecidos (duros, até 12 voltas), os três padrões mantêm-se; só com as voltas 2 a 6 dos dois, desaparecem.

Os outros quatro pares fizeram estratégias de pneus diferentes. Sem a condição dos pneus, a regra do m3 daria cinco padrões em três deles: GAS/OCO (C7 +0,05 s e C11 +0,13 s), STR/ALO (C6 −0,11 s e C11 −0,11 s) e BOT/ZHO (C8-C10 +0,13 s).

Qualificação:

| Par (referência, comparado) | Voltas comparáveis | Padrões, regra do m2 | Padrões, regra do m3 |
|---|---|---|---|
| GAS, OCO | 4 e 4 | – | – |
| ALO, STR | 3 e 1 | – | – |
| LEC, SAI | 7 e 6 | – | – |
| HUL, MAG | 5 e 3 | – | – |
| BOT, ZHO | 1 e 2 | – | – |
| NOR, PIA | 4 e 5 | – | – |
| RUS, HAM | 5 e 5 | – | – |
| RIC, TSU | 3 e 1 | – | – |
| VER, PER | 5 e 5 | – | C4-C5 +0,16 s |
| ALB, COL | 6 e 2 | C7 +0,23 s, C8-C10 +0,27 s | – |
| **Total** | | **2** | **1** |

O padrão de VER/PER na Roggia (C4-C5) repete-se na corrida. Os dois de ALB/COL vêm de seis voltas de um contra duas do outro.

### Quantos padrões aparecem sem haver diferença

| Sem diferença real: falsos padrões | Regra do m2 | Regra do m3 |
|---|---|---|
| Mesmo piloto, 5 voltas contra outras 5 | 11,5 % | 1,3 % |
| Mesmo piloto, 20 voltas contra outras 20 | 2,0 % | 5,6 % |
| Volta a volta, voltas independentes | não se aplica | 0,6 % |
| Volta a volta, blocos de 8 voltas seguidas | não se aplica | 2,4 % |

Nas duas primeiras linhas, as voltas de um piloto são divididas ao acaso em dois grupos: qualquer padrão é falso. Nas outras duas, as diferenças reais são centradas em zero e trocam de sinal ao acaso.

- Com cinco voltas, a regra do m2 vê um padrão falso em cada nove curvas. O m2 já avisava que era permissiva com poucas voltas.
- Com vinte voltas falha pouco porque quase não dá padrões: exige uma diferença maior do que a variação entre voltas. Uma margem de 95 % falha, por definição, em cerca de 5 % dos casos.
- Na corrida, a app compara volta a volta, e aí os falsos padrões ficam entre 0,6 % e 2,4 %.
- Comparar a volta n de um com a volta n do outro evita ainda o efeito do combustível. A segunda metade da corrida de um piloto contra a primeira metade dele próprio dá padrões em 18 dos 19 pilotos com voltas suficientes, sempre a favor da segunda (medido à parte, a 31/12/2026).

### Em que fase se perde

Corrida:

| Fronteiras das fases | Soma das quatro diferenças, sem sinal (mediana) | Margem de erro por fase (mediana) |
|---|---|---|
| pontos de cada piloto (m2) | 0,43 s | ±0,13 s |
| mesmo troço de pista (m3) | 0,11 s | ±0,03 s |

Na qualificação os valores são 0,61 s (±0,43 s) com os pontos de cada piloto e 0,11 s (±0,09 s) com o mesmo troço.

Com os pontos de cada piloto, cada fase cobre um troço de pista diferente. Quem trava mais tarde tem uma aproximação mais longa e parece perder tempo nela. O m2 descrevia este custo e aceitava-o; com dados reais é cerca de quatro vezes maior do que a diferença a medir, e troca a fase escrita no cartão.

### Erro do cálculo

O tempo de cada setor, calculado pela app, contra o tempo oficial:

| Setor (927 voltas) | Desvio-padrão do erro | 95 % das voltas até | Máximo | Erro que fica na mediana de um piloto (desvio-padrão; máximo) |
|---|---|---|---|---|
| 1 | 0,020 s | 0,040 s | 0,12 s | 0,006 s; 0,010 s |
| 2 | 0,021 s | 0,041 s | 0,08 s | 0,007 s; 0,014 s |
| 3 | 0,018 s | 0,034 s | 0,09 s | 0,008 s; 0,017 s |

| Setor (77 voltas) | Desvio-padrão do erro | 95 % das voltas até | Máximo | Erro que fica na mediana de um piloto (desvio-padrão; máximo) |
|---|---|---|---|---|
| 1 | 0,018 s | 0,033 s | 0,06 s | 0,011 s; 0,023 s |
| 2 | 0,018 s | 0,038 s | 0,05 s | 0,013 s; 0,029 s |
| 3 | 0,015 s | 0,031 s | 0,04 s | 0,013 s; 0,029 s |

Numa volta, o tempo de um troço tem um erro de cerca de 0,02 s. A mediana das voltas de um piloto reduz esse erro, mas ainda deixa até 0,03 s. Por isso uma diferença menor do que 0,03 s (`PISO_DIF_S`) nunca é um padrão, por muitas voltas que haja.

### Como se calcula a margem de erro

Margem de erro (95 %) da mediana = 1,2533 × t × desvio-padrão ÷ √n. O n é o número de voltas. O t cresce quando há poucas: 2,8 com 5 voltas, 2,0 com 30.

Testámos duas alternativas menos sensíveis a voltas fora do normal:

| Como se mede a variação | Padrões na corrida | Falsos padrões (blocos de 4 voltas) | Falsos padrões (5 voltas) | Diferenças reais de 0,08 s encontradas |
|---|---|---|---|---|
| Desvio-padrão (a escolhida) | 11 | 1,6 % | 2,6 % | 77 % |
| Mediana dos desvios | 12 | 3,8 % | 8,1 % | 88 % |
| Voltas ordenadas, sem desvio-padrão | 13 | 4,9 % | 5,5 % | 90 % |

Ficou a que dá menos falsos padrões, porque agir sobre ruído é o erro que o m2 considera mais grave. O preço é deixar passar diferenças reais pequenas: RUS perde 0,088 s (±0,088 s) para HAM na Roggia, em 31 de 40 voltas, e fica não conclusivo por pouco.

### Limites desta calibração

- Um só evento. Os valores de 0,03 s e de 5 voltas de idade dos pneus podem não servir noutros circuitos.
- Os padrões perto da margem são frágeis. Em VER/PER, tirar as voltas 5 e 9 baixa os padrões de quatro para dois; ficam a C7 e a C11.
- Metade dos pares da corrida não tem comparação.
- Na qualificação há uma a sete voltas por piloto. A margem de erro cresce tanto que quase nada é conclusivo.

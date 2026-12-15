# Calibração e medições

Gerado pela execução do plano `plans/carregar-sessao-analise-fastf1.md`.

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

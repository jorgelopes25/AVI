# Formato de dados do protótipo AVI

Escrito para: o grupo, a preparar o m3 (tarefa 1, formato de dados). Base: perfis de três sessões de 2026 (`cache/perfil/*.json`), gerados com FastF1 3.10.0 pelo `ferramentas/perfil_fastf1.py`. Os valores são medidos; onde não o são, diz-se.

Atualizado a 30/12/2026 com o que a app usa. As medições (secções 5 e 6) são as de 15/12/2026.

Sessões analisadas:

| Sessão | Voltas | Válidas | Curvas na API |
|---|---|---|---|
| Mónaco 2026, qualificação | 484 | 135 | 19 |
| Mónaco 2026, corrida | 1452 | 1136 | nenhuma (ver abaixo) |
| Monza (Itália) 2026, qualificação | 307 | 98 | 11 |

## 1. Camadas

| Camada | Onde está | Conteúdo | Quem a gera |
|---|---|---|---|
| **Bruta** | `cache/tabelas/<sessão>/`, em `.parquet` ou, sem o `pyarrow`, em `.csv.gz` | `laps`, `car_data`, `pos_data`, `results`, `curvas`, tal como a API devolve; tempos em segundos | `ferramentas/descarregar_corridas.py` ou `perfil_fastf1.py` |
| **Alinhada** | em memória | amostras por volta, numa grelha regular de distância | `formato_dados.alinhar()` |
| **Derivada** | em memória | `fases`, `consistencia`, `prioridades`, `diferenca`, `tracado` | `analise.analisar()` |

A camada alinhada **não é guardada**: é recalculada a partir da bruta. Uma volta do Mónaco tem cerca de 300 amostras (4,17 Hz × ~72 s); a alinhada das 135 voltas válidas tem 88 020 linhas e é gerada de uma vez em poucos segundos. Recalcular é mais simples do que manter uma cópia que pode ficar desatualizada. (O tempo de geração não foi medido com precisão.)

## 2. Tabelas e colunas

O esquema completo, com tipo, unidade e descrição, está em `ESQUEMA` no [formato_dados.py](../formato_dados.py). Resumo:

| Tabela | Chave | Colunas principais | Origem | Vista / tarefa |
|---|---|---|---|---|
| `laps` | Driver + LapNumber | LapStartTime, Time, LapTime (s), Compound, TyreLife, **Valida** | FastF1 + regras de validade (m2 5.3) | V1, T1 |
| `car` | Driver + SessionTime | Speed (km/h), nGear, Throttle (%), Brake (bool), RPM | FastF1 `car_data` | base de V1 a V3 |
| `alinhada` | Driver + LapNumber + dist_m | t_s, Speed, nGear, Throttle (0-100), Brake, t_tel (o mesmo instante no relógio da telemetria) | cálculo | V1 a V3, T2 |
| `curvas` | Number | início da travagem (Distance), Fim, Nome ("C4-C5"), Local ("Roggia"); na bruta, os marcadores do FastF1 | zonas de travagem da volta mais rápida; os marcadores só dão os nomes | V1, V2, V5 |
| `fases` | Driver + LapNumber + Curva | t_aprox, t_trav, t_saida, t_resto, t_seg; pontos de travagem, apex e saída (m); velocidade mínima, de chegada (a mais alta antes de travar) e de saída; mudança no apex | cálculo (m2 5.3) | V2, V5, T2 |
| `consistencia` | Curva | Estado (padrao ou nc), dif_med_s, margem_s, n_voltas, n_total, Motivo_nc | cálculo (m2 5.3) | V1, V3, T3 |
| `prioridades` | Curva | Fase, Acao (com o valor: "Levar mais ~4 km/h no apex"), tempo_potencial_s, margem_s, confianca, n_total | cálculo (m2 5.4) | V4, T4 |

`pos_data` é obrigatória. A validação contra os setores mostrou que a velocidade integrada deriva, e a distância passou a juntar a posição com a velocidade (`distancia.volta_na_pista`). Também dá o desenho do circuito.

## 3. Regras do m2 refletidas no formato

- **Fases** medidas no mesmo troço para os dois, marcado pelos pontos medianos da referência; o m2 usava os pontos de cada piloto (ver [trabalho_m3.md](trabalho_m3.md#o-que-mudou-no-cálculo)). Invariante: `t_aprox + t_trav + t_saida + t_resto = t_seg`, com tolerância de 1 ms. É o que `validar()` verifica.
- **Incerteza em metros por ponto**: uma amostra de `car` representa a distância percorrida entre duas amostras. A camada alinhada guarda `dist_m` na grelha; a incerteza de cada ponto de travagem é a distância entre amostras medida na volta (ver secção 5).
- **n.c. como estado explícito**: a curva sem padrão não é omitida; fica em `consistencia` com o Estado "nc" e o motivo em `Motivo_nc`. Em `prioridades` só entram padrões.
- **Número de voltas junto de cada conclusão**: `confianca` é sempre o número de voltas válidas que sustentam o padrão, e `validar()` recusa valores acima do total de voltas válidas.
- **Mediana na corrida**: a vista V1 de corrida usa a mediana por curva, não a melhor volta (m2 5.4).

## 4. Decisões e alternativas

**Formato de ficheiro: Parquet (escolhido) vs CSV comprimido.** O Parquet guarda tipos (bool, inteiro, datetime) sem ambiguidade; o CSV obrigaria a reconverter `Brake` e `nGear`. O `perfil_fastf1.py` cai para `csv.gz` se o `pyarrow` não estiver instalado. Não medimos o tamanho do CSV para comparar; a escolha é pelos tipos.

**Tabela de amostras em formato longo (escolhido) vs largo.** `car` tem uma linha por amostra e por piloto, com a coluna `Driver`. O formato largo (uma coluna por piloto) obrigaria a 22 colunas e a alinhar tempos diferentes; no formato longo, cada volta é um filtro.

**Grelha de distância de 5 m (escolhido).** Medido: entre amostras, a mediana é de 6,7 m numa curva lenta (Mónaco) e 7,0 m (Monza); a mediana numa reta é de 18,5 m (Mónaco) e 21,1 m (Monza). Uma grelha de 5 m é mais fina do que a amostra em qualquer caso, por isso há interpolação; a alternativa de 20 m, igual à amostra das retas, perderia o detalhe das curvas, onde a diferença se forma. O custo é interpolar `Speed` e `Throttle`; `nGear` e `Brake` usam a amostra mais próxima, porque são discretos.

**Normalização do comprimento de cada volta (abandonada).** Deixou de ser precisa com a distância pela posição; a função antiga ficou em `alinhar_velocidade`, para comparar. A integral da velocidade varia de volta para volta. Em Monza, o comprimento integrado das voltas válidas da qualificação vai de 5721 m a 6005 m (desvio de 284 m entre pilotos); no Mónaco, de 3229 m a 3288 m (59 m). Escalar cada volta para a mediana da sessão remove esse desvio, mas também apaga diferenças reais de comprimento de trajetória. A validação contra os setores oficiais mostrou que não chegava (plano, D3).

**Alternativas rejeitadas, pelos números:**
- *Guardar a camada alinhada em disco*: recalcula-se em segundos, e uma cópia podia ficar desatualizada se o limiar de consistência mudar.
- *Limiar de `Throttle` a 100*: rejeitado por causa dos dados, ver secção 6.

## 5. Medições que sustentam o formato

**Amostragem.** `car_data` e `pos_data` têm 4,17 Hz (intervalo mediano de 0,24 s) nas três sessões. Confirma o "cerca de 4 Hz" do m2.

**Voltas válidas.**
- Mónaco qualificação: 135 de 484. A exclusão mais pesada é a dos 107% (136 voltas), seguida das entradas e saídas das boxes (100 e 94).
- Monza qualificação: 98 de 307. Entradas e saídas das boxes excluem 101 cada; os 107% excluem 5.
- Mónaco corrida: 1136 de 1452. Há 127 voltas com pista que não está em verde e 25 anuladas.

Por piloto, o número de voltas válidas é baixo na qualificação: de 2 a 9 no Mónaco e de 2 a 6 em Monza. Com 3 voltas, a regra dos 70% exige que as três concordem; o m2 já reconhece essa fragilidade.

**Incerteza.** O m2 diz "12 m numa curva lenta, até 20 m nas rápidas". Medido: 6,7 m (Mónaco) e 7,0 m (Monza) numa curva lenta, 18,5 e 21,1 m numa reta. A diferença é de quase o dobro na curva lenta. Ver secção 7.

## 6. Problemas encontrados nos dados

1. **`Throttle` até 104.** O valor máximo é 104 nas três sessões, e aparece em 35% das linhas do Mónaco qualificação, 42% de Monza e 15% da corrida. Não são erros aleatórios: é um teto da fonte. Por isso a camada bruta guarda o valor como vem, e a alinhada limita a 0-100. O critério "saída a 98%" do m2 tem de ser aplicado à escala limitada.
2. **`nGear` impossível em Monza.** 98 linhas têm mudança de 9 a 49, todas com velocidade zero (mediana 0 km/h), e são de dois pilotos (PIA com 64 linhas, NOR com 34). Parece um erro do sinal na box ou na garagem. `validar()` assinala-o; a análise deve excluir estas linhas, ou excluir as voltas dos dois pilotos, até se confirmar a causa.
3. **Sem curvas na corrida do Mónaco.** `get_circuit_info()` falhou (`KeyError: 'Date'`), e o perfil ficou com `circuito: None`. O circuito é o mesmo da qualificação, por isso a corrida deve usar as curvas da qualificação. Se a falha for da API, é preciso uma regra explícita para isso no m3.
4. **Um piloto sem voltas na corrida.** VER tem uma volta na corrida do Mónaco, sem volta válida. O piloto não entra nas comparações dessa sessão. Vale verificar a causa antes de a usar na demonstração.
5. **Comprimento integrado abaixo do oficial, a confirmar.** As voltas integradas do Mónaco medem cerca de 3,26 km. Os comprimentos oficiais (cerca de 3,34 km no Mónaco e 5,79 km em Monza) não estão nos dados; a diferença tem de ser confirmada antes de a tratar como erro.

## 7. Divergências com o relatório m2

O m3 tem de corrigir ou justificar estes pontos:

| Relatório m2 | Medido | Ação no m3 |
|---|---|---|
| "12 m numa curva lenta" (5.3) | 6,7 m (Mónaco) e 7,0 m (Monza), mediana | corrigir o valor, ou explicar que o 12 m é um limite superior |
| "12 a 20 m nos pontos de travagem e de apex" (6) | 6,7 a 21,1 m conforme a curva | reescrever o intervalo com os valores medidos |
| "cerca de 4 Hz" (5.3, 6) | 4,17 Hz | confirmado |
| Curvas em todas as sessões (5.3) | corrida do Mónaco sem curvas | acrescentar a regra de reutilizar as curvas da qualificação |
| Comprimento das voltas "normalizado" (5.3) | a dispersão da integral é de 284 m em Monza | confirmar que a normalização é mesmo necessária, com números |

## 8. Validação

`formato_dados.py` tem `validar()`, que devolve a lista de problemas (lista vazia = formato respeitado). Verifica:
- colunas e tipos de cada tabela, contra `ESQUEMA`;
- `nGear` entre 0 e 8 e `Throttle` até 104 na camada bruta;
- `Throttle` entre 0 e 100, `dist_m` crescente e passo constante na camada alinhada;
- fases que somam o segmento (tolerância de 1 ms);
- `confianca` não superior às voltas válidas.

Para validar todas as sessões em cache, com a análise dos dois pilotos mais rápidos de cada uma: `python formato_dados.py`.

Resultado nos dados reais:

| Sessão | Resultado |
|---|---|
| Mónaco qualificação | OK, sem problemas |
| Monza qualificação | 1 problema: `nGear` fora de 0-8 em 98 linhas (secção 6, ponto 2) |
| Mónaco corrida | OK, sem problemas |

A 30/12/2026, já com `fases` e `prioridades`: GP de Itália de 2024 (qualificação e corrida) e sessões ilustrativas sem problemas.

## 9. O que fica por fazer

- Confirmar a causa dos `nGear` impossíveis em Monza 2026. Não devem afetar a análise, porque só aparecem com o carro parado.
- Correr `python formato_dados.py` com as sessões de 2026.

Resolvido: `fases` e `prioridades` são geradas; uma sessão sem curvas usa as de outra sessão do mesmo GP (secção 6, ponto 3); a normalização foi abandonada.

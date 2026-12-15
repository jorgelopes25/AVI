"""Constantes do projeto AVI. Um único sítio para limiares, cores e tolerâncias (m2, secções 5.3 a 5.7)."""

# Tratamento (m2 5.3)
LIMIAR_107 = 1.07              # volta válida se não for mais lenta do que 107 % da melhor volta do piloto
CONSISTENCIA_MIN = 0.70        # fração mínima de voltas válidas com o mesmo sinal para ser padrão
SAIDA_PCT = 98.0              # acelerador "sustentado" a este valor (%)
SAIDA_AMOSTRAS = 3            # nº de amostras consecutivas acima de SAIDA_PCT (suposição do plano)
DT_AMOSTRA_S = 0.24           # intervalo mediano entre amostras da API (medido: 4,17 Hz, passo 3)
DURACAO_SAIDA_S = SAIDA_AMOSTRAS * DT_AMOSTRA_S   # acelerador sustentado durante este tempo (~0,72 s)
PASSO_M = 5.0                 # passo da grelha de distância (m)
LIMITE_SETOR_M = 50.0         # fronteira de setor a mais deste valor da mediana = volta excluída
INCERTEZA_AMOSTRA_M = 7.0     # metros entre amostras numa curva lenta (medido no passo 3: 6,7 a 7,5 m)
LIMITE_THROTTLE_API = 104.0   # valor máximo reportado pela API em 2026

# Tolerâncias dos testes (plano, secção 8)
TOLERANCIA_FASES_S = 1e-3     # somas de fases (1 ms)
TOLERANCIA_VOLTA_S = 0.10     # diferença acumulada contra diferença de tempo de volta
TOLERANCIA_SETOR_MEDIANA_S = 0.10
TOLERANCIA_SETOR_MAXIMO_S = 0.30   # aplicado ao percentil 95 (D5 do plano; o máximo é reportado)

# Paleta do projeto (m2 5.7)
AZUL = "#2A78D6"       # volta de referência, ganho
LARANJA = "#EB6834"    # volta comparada, perda
CINZENTO = "#A7A59C"   # não conclusivo, incerteza
AREIA = "#F1EFE8"      # fundos de fase
GRAFITE = "#1F1F1D"    # texto e medianas

# Sessões de teste (plano, secção 3)
SESSOES_TESTE = {
    "qualificacao": ("2026_Monaco_Q", 2026, "Monaco Grand Prix", "Q"),
    "corrida": ("2026_Japanese_Grand_Prix_R", 2026, "Japanese Grand Prix", "R"),
    "circuito_rapido": ("2026_Italian_Grand_Prix_Q", 2026, "Italian Grand Prix", "Q"),
}

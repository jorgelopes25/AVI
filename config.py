"""Constantes do projeto AVI. Um único sítio para limiares, cores e tolerâncias (m2, secções 5.3 a 5.7)."""

# Tratamento (m2 5.3)
LIMIAR_107 = 1.07              # volta válida se não for mais lenta do que 107 % da melhor volta do piloto
CONSISTENCIA_MIN = 0.70        # fração mínima de voltas válidas com o mesmo sinal para ser padrão
SAIDA_PCT = 98.0              # acelerador "sustentado" a este valor (%)
SAIDA_AMOSTRAS = 3            # nº de amostras consecutivas acima de SAIDA_PCT (suposição do plano)
DT_AMOSTRA_S = 0.24           # intervalo mediano entre amostras da API (medido: 4,17 Hz, passo 3)
DURACAO_SAIDA_S = SAIDA_AMOSTRAS * DT_AMOSTRA_S   # acelerador sustentado durante este tempo (~0,72 s)
PAUSA_TRAVAO_S = 0.5          # pausa máxima no travão dentro da mesma travagem (s)
PASSO_M = 5.0                 # passo da grelha de distância (m)
ALISAMENTO_S = 8.0            # janela em que a posição corrige a deriva da velocidade integrada (s; docs/calibracao.md)
LIMITE_SETOR_M = 50.0         # fronteira de setor a mais deste valor da mediana = volta excluída
INCERTEZA_AMOSTRA_M = 7.0     # metros entre amostras numa curva lenta (medido no passo 3: 6,7 a 7,5 m)
LIMITE_THROTTLE_API = 104.0   # valor máximo reportado pela API em 2026

# Fases da curva, revistas no m3 (medições em docs/calibracao.md)
FRONTEIRAS_FASES = "referencia"   # "referencia" = o mesmo troço de pista para os dois; "piloto" = pontos de cada um (m2, 5.3)

# Regra do padrão, revista no m3 (medições em docs/calibracao.md)
REGRA_PADRAO = "margem"       # "margem" = volta a volta com margem de erro; "m2" = regra original do m2 (5.3)
IDADE_PNEUS_MAX = 5           # corrida: diferença máxima de idade dos pneus entre duas voltas comparáveis (voltas)
VOLTAS_MIN = 5                # corrida: mínimo de voltas comparáveis para poder haver padrões
PISO_DIF_S = 0.03             # erro do cálculo que a mediana não elimina (desvio medido entre dois pilotos: 0,02 s)
DIF_KMH_MIN = 2.0             # diferença de velocidade com significado: a API arredonda ao km/h e só mede a cada 0,24 s
ERRO_TROCO_S = 0.02           # erro de um troço numa só volta (desvio-padrão face aos setores oficiais)
ERRO_PONTO_S = 0.02           # erro do tempo num ponto da pista, numa só volta (desvio-padrão)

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

# Etiquetas (nenhum cálculo depende delas)
# nome da zona, pelo número oficial da primeira curva; sem nome aqui, mostra-se só o número
NOMES_CURVAS = {"Italian": {1: "Rettifilo", 4: "Roggia", 6: "Lesmo 1", 7: "Lesmo 2", 8: "Ascari", 11: "Parabolica"}}
EVENTOS = {
    "Abu_Dhabi": "de Abu Dhabi", "Australian": "da Austrália", "Austrian": "da Áustria", "Azerbaijan": "do Azerbaijão",
    "Bahrain": "do Barém", "Barcelona": "de Barcelona", "Belgian": "da Bélgica", "British": "da Grã-Bretanha", "Canadian": "do Canadá",
    "Chinese": "da China", "Dutch": "dos Países Baixos", "Emilia_Romagna": "da Emília-Romanha", "French": "de França",
    "Hungarian": "da Hungria", "Italian": "de Itália", "Japanese": "do Japão", "Las_Vegas": "de Las Vegas",
    "Mexico_City": "da Cidade do México", "Miami": "de Miami", "Monaco": "do Mónaco", "Portuguese": "de Portugal", "Qatar": "do Catar",
    "Saudi_Arabian": "da Arábia Saudita", "Singapore": "de Singapura", "Spanish": "de Espanha", "S_o_Paulo": "de São Paulo",
    "United_States": "dos Estados Unidos",
}

# Sessões de teste (plano, secção 3)
SESSOES_TESTE = {
    "qualificacao": ("2026_Monaco_Q", 2026, "Monaco Grand Prix", "Q"),
    "corrida": ("2026_Japanese_Grand_Prix_R", 2026, "Japanese Grand Prix", "R"),
    "circuito_rapido": ("2026_Italian_Grand_Prix_Q", 2026, "Italian Grand Prix", "Q"),
}

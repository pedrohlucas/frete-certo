"""Configurações do simulador.

Tudo o que controla o tamanho e o comportamento dos dados gerados fica aqui,
num lugar só. Para gerar uma frota maior, por exemplo, basta mudar
NUM_CAMINHOES, sem mexer no resto do código.
"""

from pathlib import Path

# Semente aleatória: com a mesma semente, o simulador gera sempre os mesmos
# dados. Isso torna os resultados reproduzíveis (e os testes confiáveis).
SEMENTE = 42

# Pasta onde os arquivos gerados são salvos (fica fora do Git, ver .gitignore).
PASTA_SAIDA = Path("data") / "raw"

ANO_REFERENCIA = 2026

NUM_CAMINHOES = 10
NUM_MOTORISTAS = 12  # alguns a mais que caminhões, para cobrir folgas e férias
NUM_CLIENTES = 15

# Faixa da tarifa negociada com cada cliente (R$ por km rodado).
# A mínima fica abaixo do custo da rota curta (São Paulo) de propósito:
# clientes com desconto grande dão prejuízo nela, mas não nas rotas longas.
TARIFA_MINIMA_POR_KM = 5.00
TARIFA_MAXIMA_POR_KM = 7.50

# ---------------------------------------------------------------------------
# Operação
# ---------------------------------------------------------------------------

# Preços semanais do diesel gerados pelo extrator da ANP.
# O período simulado é o período coberto por esses preços.
ARQUIVO_PRECOS_DIESEL = Path("data") / "staging" / "preco_diesel_anp.csv"

# Regra do tanque cheio na volta: todo caminhão volta para Santos e abastece lá.
CIDADE_ABASTECIMENTO = "SANTOS"
POSTOS_CONVENIADOS = ["AUTO POSTO PORTO", "POSTO ALEMOA", "POSTO ANCHIETA"]
# O preço pago no posto varia um pouco em torno da mediana da ANP (±2%).
VARIACAO_PRECO_POSTO = 0.02

DIAS_DE_OPERACAO = {0, 1, 2, 3, 4, 5}  # segunda (0) a sábado (5)
PROBABILIDADE_DIA_PARADO = 0.10  # sem demanda para aquele caminhão no dia

HORA_SAIDA = (5.0, 9.0)  # o caminhão sai entre 5h e 9h
VELOCIDADE_MEDIA_KMH = 45  # inclui serra e trânsito
HORAS_ESPERA_TERMINAL = (1.0, 5.0)  # fila para retirar o contêiner no porto
HORAS_DESCARGA = (1.0, 2.5)  # descarga no galpão do cliente

KM_ENTRE_PREVENTIVAS = 20_000
CUSTO_PREVENTIVA = (2_500, 4_000)
PROBABILIDADE_CORRETIVA_POR_VIAGEM = 0.015
CUSTO_CORRETIVA = (800, 8_000)

# ---------------------------------------------------------------------------
# Anomalias de negócio plantadas: é o que a análise precisa descobrir
# ---------------------------------------------------------------------------

# Um caminhão com defeito: o consumo piora aos poucos até o fim do período,
# e ele quebra com mais frequência.
CAMINHAO_COM_DEFEITO = 4
PIORA_MAXIMA_DO_CONSUMO = 0.25  # no fim do período, faz 25% menos km por litro
MULTIPLICADOR_CORRETIVA_DEFEITO = 3

# Um motorista que registra mais litros do que abasteceu (desvio de combustível).
MOTORISTA_FRAUDADOR = 7
PROBABILIDADE_FRAUDE = 0.5
EXCESSO_DE_LITROS_NA_FRAUDE = (1.15, 1.40)

# ---------------------------------------------------------------------------
# Erros de qualidade plantados nos arquivos: é o que o pipeline precisa pegar
# ---------------------------------------------------------------------------

TAXA_DE_ERRO_POR_TIPO = 0.02  # 2% das linhas recebem cada tipo de erro

# O gabarito (dados verdadeiros e lista de erros) fica separado dos dados
# brutos: o pipeline nunca pode ler essa pasta, só os testes de avaliação.
PASTA_GABARITO = Path("data") / "gabarito"

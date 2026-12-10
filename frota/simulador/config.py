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
TARIFA_MINIMA_POR_KM = 5.80
TARIFA_MAXIMA_POR_KM = 7.50

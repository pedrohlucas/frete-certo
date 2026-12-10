# Simulador

Como não existem dados públicos da operação de uma transportadora, o projeto
gera os seus próprios dados, seguindo as regras de negócio de
[modelo-de-dados.md](modelo-de-dados.md) e usando o preço real do diesel da ANP.

```powershell
python -m frota.pipeline.extrair_anp   # 1. preços reais do diesel
python -m frota.simulador              # 2. cadastros + operação
```

O período simulado é o período coberto pelos preços da ANP. Com a mesma
semente (`SEMENTE` em `frota/simulador/config.py`), os dados são sempre os mesmos.

## O que é gerado

**`data/raw/`: os dados brutos, como chegariam dos sistemas da empresa**

| Arquivo | Sistema imitado | Formato |
|---|---|---|
| `rotas.csv`, `caminhoes.csv`, `motoristas.csv`, `clientes.csv` | Cadastros | `,`, UTF-8 |
| `viagens.csv` | Sistema de viagens (TMS) | `,`, UTF-8, datas ISO, IDs internos |
| `abastecimentos.csv` | Cartão combustível | `;`, Latin-1, vírgula decimal, identifica o caminhão pela **placa** e não sabe a viagem |
| `manutencoes.csv` | Planilha da oficina | `;`, UTF-8, valores `R$ 1.234,56`, placa, tipo escrito de vários jeitos |

**`data/gabarito/`: as respostas, para avaliar o pipeline e a análise**

- `verdade_*.csv`: os dados limpos, antes dos erros.
- `erros_plantados.csv`: cada erro plantado (tabela, identificador, tipo).

O pipeline **nunca** lê a pasta `gabarito`.

## Erros de qualidade plantados (o pipeline precisa encontrar)

Cerca de 2% das linhas de cada arquivo recebem cada tipo de erro:

| Arquivo | Erro |
|---|---|
| viagens | Saída e chegada trocadas (`chegada_antes_da_saida`) |
| abastecimentos | Placa como `abc-1d23` (`placa_mal_formatada`) |
| abastecimentos | Litros em branco (`litros_ausente`) |
| abastecimentos | Odômetro com um dígito a menos (`odometro_digitado_errado`) |
| abastecimentos | Data em formato ISO (`data_formato_diferente`) |
| abastecimentos | Transação repetida (`duplicado`) |
| manutencoes | Placa que não existe na frota (`placa_inexistente`) |
| manutencoes | Valor negativo (`valor_negativo`) |
| manutencoes | Ordem de serviço repetida (`duplicado`) |

## Anomalias de negócio plantadas (a análise precisa descobrir)

| Anomalia | Como aparece nos dados |
|---|---|
| Caminhão com defeito (`CAMINHAO_COM_DEFEITO`) | Consumo (km/l) piora semana a semana e quebra 3× mais |
| Motorista fraudador (`MOTORISTA_FRAUDADOR`) | Registra 15% a 40% mais litros em metade dos abastecimentos |

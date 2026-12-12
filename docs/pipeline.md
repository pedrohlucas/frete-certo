# Pipeline de validação e transformação

Lê os arquivos brutos da operação (`data/raw/`), encontra e trata os
problemas de qualidade e grava a camada **staging** (`data/staging/`).

```powershell
python -m frota.pipeline.processar   # trata os dados
python -m frota.pipeline.avaliar     # compara com o gabarito (critério de aceite 5)
```

## O que é gravado em `data/staging/`

| Arquivo | Conteúdo |
|---|---|
| `viagens.csv`, `abastecimentos.csv`, `manutencoes.csv` | Tabelas limpas, com tipos certos e no formato do modelo de dados |
| `rotas.csv`, `caminhoes.csv`, `motoristas.csv`, `clientes.csv` | Cadastros (já chegam limpos, são só copiados) |
| `quarentena_*.csv` | Linhas que não dá para corrigir com segurança, com o `motivo` |
| `problemas_encontrados.csv` | Todo problema encontrado e o que foi feito com ele |

## Política de tratamento (decidida em 2026-12-12)

| Problema | Ação | Por quê |
|---|---|---|
| Linha duplicada | Removida | A primeira ocorrência fica |
| Placa mal formatada | Corrigida (`abc-1d23` → `ABC1D23`) | A correção é óbvia |
| Placa inexistente | Quarentena | Não sabemos de qual caminhão é |
| Data em outro formato | Corrigida | Os dois formatos são inequívocos |
| Litros em branco | Recalculado (valor total ÷ preço do litro) | A conta é exata |
| Odômetro com dígito a menos | Só o odômetro é apagado | Ele não entra na margem; o custo do diesel continua |
| Chegada antes da saída | Datas destrocadas | A correção é óbvia |
| Valor de manutenção negativo | Quarentena | Pode ser um estorno de verdade |

## Ligação entre abastecimento e viagem

O cartão combustível não sabe a viagem: só a placa e o horário. Pela regra do
**tanque cheio na volta**, o abastecimento pertence à última viagem do mesmo
caminhão que chegou até 3 horas antes (`pd.merge_asof`). Um abastecimento sem
viagem nessa janela vai para a quarentena.

## Resultado com os dados de janeiro/2026

- 27 de 27 erros plantados detectados (100%), sem falsos alarmes.
- 100% dos abastecimentos ligados à viagem certa.
- Critério de aceite 5 (≥ 90%): **aprovado**.

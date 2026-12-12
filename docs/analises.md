# Análises (camada analytics)

As visões ficam em [sql/02_analytics.sql](../sql/02_analytics.sql) e são
criadas pela carga (`python -m frota.banco.carregar`). Todas leem só da
camada `staging`.

| Visão | Pergunta de negócio |
|---|---|
| `analytics.margem_por_viagem` | Quanto cada viagem deu de lucro ou prejuízo? (base de todas as outras) |
| `analytics.margem_por_cliente` | Quais clientes dão lucro e quais dão prejuízo? |
| `analytics.margem_por_rota` | Quais rotas são mais rentáveis? Qual a tarifa de equilíbrio? |
| `analytics.resumo_mensal` | Como está a empresa mês a mês? |
| `analytics.consumo_por_caminhao` | Algum caminhão gasta diesel demais? |
| `analytics.consumo_semanal_por_caminhao` | O consumo de algum caminhão está piorando? |
| `analytics.consumo_por_motorista` | Algum motorista registra mais diesel do que o caminhão gasta? |

## Como a margem é calculada

```
margem = frete − (diesel + pedágio + motorista + manutenção rateada)
manutenção rateada = (manutenção do caminhão no mês ÷ km do caminhão no mês) × km da viagem
```

As manutenções em quarentena (placa inexistente, valor negativo) ficam fora
até serem conferidas. `tests/test_analytics.py` confere que o SQL dá o mesmo
resultado que as funções de `frota/negocio/` para cada viagem.

## Como o consumo por motorista é comparado

O consumo depende muito do caminhão, então comparar motoristas pelo km/l
direto seria injusto: quem dirigiu o caminhão com defeito pareceria pior.
Cada viagem é comparada com o consumo **mediano do mesmo caminhão na mesma
semana** (`indice_consumo`). Abaixo de 0,85, ou seja, 15% mais litros que o
normal, a viagem é marcada como suspeita.

## O que os dados de janeiro/2026 mostram

- **Empresa:** R$ 334,7 mil de faturamento, R$ 62,6 mil de margem (18,7%),
  18 de 213 viagens com prejuízo.
- **Rotas:** quanto mais curta, pior. São Paulo tem margem de 10,7% e 12
  viagens com prejuízo; Campinas tem 29,2% e nenhuma. Na rota de São Paulo a
  tarifa de equilíbrio é R$ 5,30/km: clientes abaixo disso pagam para ser atendidos.
- **Clientes:** *das Neves Indústria e Comércio* (São Paulo, R$ 5,31/km) fecha
  o mês com margem de 0,6% e 4 viagens com prejuízo.
- **Caminhão 4 (SIZ2A65):** consumo 15,3% pior que a referência do modelo,
  piorando toda semana (2,25 → 2,05 → 1,92 → 1,78 km/l). Indício de defeito.
- **Motorista 7:** o único com viagens suspeitas (5 de 15), registrando mais
  litros do que o próprio caminhão costuma gastar. Indício de fraude.

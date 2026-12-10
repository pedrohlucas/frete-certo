# Gestão de Frota — Definição do Problema

## 1. Contexto
Uma transportadora rodoviária B2B, com uma frota de 10 caminhões, leva cargas
do Porto de Santos até clientes em São Paulo (capital), Guarulhos e Campinas.

## 2. Problema
Hoje os custos e as viagens são controlados em planilhas e papel. Os registros
se perdem, não há histórico confiável e é difícil visualizar os números.
Consequência: a empresa não sabe quanto cada caminhão custa por km nem qual é
a margem de cada viagem, e pode estar cobrando fretes que dão prejuízo sem perceber.

## 3. Usuário
Gerente de frota: acompanha os caminhões, as viagens, os custos (diesel,
pedágio, motorista, manutenção) e decide preços, rotas e manutenção.

## 4. Objetivos
- Prevenir prejuízos.
- Apoiar decisões estratégicas sobre preço, rotas e clientes.
- Saber exatamente de onde vem e para onde vai o dinheiro.

## 5. Perguntas de negócio
**Pergunta central:** o frete que cobramos cobre todos os nossos custos?

| Pergunta | Decisão que ela apoia |
|---|---|
| Qual é a margem de cada viagem, rota e cliente? | Reajustar o preço ou rever a rota |
| Qual é o custo por km e o consumo (km/l) de cada caminhão? | Investigar defeito, manter ou trocar o caminhão |
| Qual é o custo de manutenção de cada caminhão (preventiva x corretiva)? | Ajustar a frequência da manutenção preventiva |
| Qual é o tempo médio de viagem de cada rota? | Rever horários e paradas |

## 6. Escopo
**Dentro do MVP:**
- 1 transportadora, 10 caminhões, rotas saindo de Santos para SP, Guarulhos e Campinas
- 1 perfil de usuário: o gerente de frota
- Simulador de dados, pipeline de dados, banco de dados, análises e site

**Fora do MVP (futuro):**
- Várias transportadoras na mesma plataforma (multi-tenant)
- Login com perfis (comercial, cliente...)
- Rastreio de carga para o cliente
- Localização dos caminhões em tempo real (GPS)
- Rotas para outros estados
- Índice de avaria e LTV de clientes
- Carga fracionada (vários clientes no mesmo caminhão, com rateio de custos)

## 7. Modelo de frete
Carga fechada (lotação): cada viagem atende um único cliente, normalmente
transportando um contêiner do Porto de Santos até o galpão dele.

Frete = tarifa por km × km rodados (ida + volta) + pedágios

Motivo: uma regra de preço clara e igual para todos os clientes, e um cálculo
de margem simples (1 viagem = 1 cliente, sem rateio de custos).

## 8. Fontes de dados
**Reais (públicas):**
- ANP: preço semanal do diesel por município
- Tabela FIPE: valor de mercado dos caminhões

**Simuladas (nosso simulador):**
- Viagens, abastecimentos, manutenções, km rodados e fretes cobrados
- Com erros e anomalias plantados de propósito, para testar o pipeline e a análise

## 9. Critérios de aceite
O MVP está pronto quando:
1. Para cada viagem, o gestor vê a receita, os custos separados (diesel,
   pedágio, motorista, manutenção) e a margem.
2. Para cada rota, o gestor vê a receita total, o custo total e a margem média,
   e as rotas com prejuízo aparecem destacadas.
3. Para cada rota, o gestor vê o tempo médio de viagem e as viagens acima da média.
4. Para cada caminhão, o gestor vê o custo por km e o consumo (km/l),
   comparados com a média da frota.
5. O pipeline detecta pelo menos 90% dos erros plantados pelo simulador.
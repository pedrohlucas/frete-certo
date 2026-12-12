-- Camada analytics: as visões que respondem às perguntas de negócio
-- (docs/definicao-do-problema.md). Todas leem só da staging.
--
-- São VIEWS: não guardam dados, recalculam a cada consulta. Com o volume
-- do projeto (centenas de viagens por mês) isso é instantâneo, e elas
-- nunca ficam desatualizadas em relação à staging.
--
-- As fórmulas seguem as regras de negócio de frota/negocio/ (margem,
-- rateio, indicadores). tests/test_analytics.py confere que o SQL e o
-- Python dão o mesmo resultado para cada viagem.

-- ---------------------------------------------------------------------------
-- 1. Margem por viagem: a base de todas as outras visões de dinheiro
-- ---------------------------------------------------------------------------

CREATE OR REPLACE VIEW analytics.margem_por_viagem AS
WITH viagens AS (
    SELECT
        v.id                                    AS viagem_id,
        v.data_saida,
        date_trunc('month', v.data_saida)::date AS mes,
        v.caminhao_id,
        v.motorista_id,
        v.cliente_id,
        v.rota_id,
        r.destino,
        r.distancia_ida_km * 2                  AS km_rodados,
        v.frete_cobrado,
        a.valor_total                           AS diesel,
        a.litros,
        v.pedagio,
        v.valor_motorista                       AS motorista
    FROM staging.viagens v
    JOIN staging.rotas r          ON r.id = v.rota_id
    JOIN staging.abastecimentos a ON a.viagem_id = v.id
),
-- Regra 3 (rateio por km no mês): manutenção do caminhão no mês
-- dividida pelos km que ele rodou no mês.
manutencao_por_km AS (
    SELECT
        km.caminhao_id,
        km.mes,
        coalesce(m.custo, 0) / km.km_no_mes AS custo_por_km
    FROM (
        SELECT caminhao_id, mes, sum(km_rodados) AS km_no_mes
        FROM viagens
        GROUP BY caminhao_id, mes
    ) km
    LEFT JOIN (
        SELECT caminhao_id, date_trunc('month', data)::date AS mes, sum(valor) AS custo
        FROM staging.manutencoes
        GROUP BY 1, 2
    ) m ON m.caminhao_id = km.caminhao_id AND m.mes = km.mes
),
com_custos AS (
    SELECT
        v.*,
        round(v.km_rodados * mk.custo_por_km, 2) AS manutencao
    FROM viagens v
    JOIN manutencao_por_km mk ON mk.caminhao_id = v.caminhao_id AND mk.mes = v.mes
)
SELECT
    *,
    diesel + pedagio + motorista + manutencao                       AS custo_total,
    frete_cobrado - (diesel + pedagio + motorista + manutencao)     AS margem,
    round(100 * (frete_cobrado - (diesel + pedagio + motorista + manutencao))
          / frete_cobrado, 1)                                       AS margem_percentual,
    round((diesel + pedagio + motorista + manutencao) / km_rodados, 2) AS custo_por_km,
    round(km_rodados / litros, 2)                                   AS km_por_litro
FROM com_custos;

-- ---------------------------------------------------------------------------
-- 2. Resumos de dinheiro
-- ---------------------------------------------------------------------------

-- Pergunta: quais clientes dão lucro e quais dão prejuízo?
CREATE OR REPLACE VIEW analytics.margem_por_cliente AS
SELECT
    c.id                                     AS cliente_id,
    c.razao_social,
    c.cidade,
    c.tarifa_por_km,
    count(*)                                 AS viagens,
    sum(m.frete_cobrado)                     AS faturamento,
    sum(m.custo_total)                       AS custo_total,
    sum(m.margem)                            AS margem,
    round(100 * sum(m.margem) / sum(m.frete_cobrado), 1) AS margem_percentual,
    count(*) FILTER (WHERE m.margem < 0)     AS viagens_com_prejuizo
FROM analytics.margem_por_viagem m
JOIN staging.clientes c ON c.id = m.cliente_id
GROUP BY c.id, c.razao_social, c.cidade, c.tarifa_por_km;

-- Pergunta: quais rotas são mais rentáveis? Quanto custa rodar 1 km em cada uma?
-- tarifa_de_equilibrio_por_km: a tarifa que zeraria a margem média da rota
-- (custo médio menos o pedágio, que é repassado, dividido pelos km).
CREATE OR REPLACE VIEW analytics.margem_por_rota AS
SELECT
    m.rota_id,
    m.destino,
    max(m.km_rodados)                        AS km_rodados_por_viagem,
    count(*)                                 AS viagens,
    sum(m.frete_cobrado)                     AS faturamento,
    sum(m.margem)                            AS margem,
    round(avg(m.margem), 2)                  AS margem_media_por_viagem,
    round(100 * sum(m.margem) / sum(m.frete_cobrado), 1) AS margem_percentual,
    count(*) FILTER (WHERE m.margem < 0)     AS viagens_com_prejuizo,
    round(avg(m.custo_por_km), 2)            AS custo_medio_por_km,
    round(avg((m.custo_total - m.pedagio) / m.km_rodados), 2) AS tarifa_de_equilibrio_por_km
FROM analytics.margem_por_viagem m
GROUP BY m.rota_id, m.destino;

-- Pergunta: como está a empresa mês a mês?
CREATE OR REPLACE VIEW analytics.resumo_mensal AS
SELECT
    mes,
    count(*)                                 AS viagens,
    sum(km_rodados)                          AS km_rodados,
    sum(frete_cobrado)                       AS faturamento,
    sum(diesel)                              AS diesel,
    sum(pedagio)                             AS pedagio,
    sum(motorista)                           AS motorista,
    sum(manutencao)                          AS manutencao,
    sum(margem)                              AS margem,
    round(100 * sum(margem) / sum(frete_cobrado), 1) AS margem_percentual,
    count(*) FILTER (WHERE margem < 0)       AS viagens_com_prejuizo
FROM analytics.margem_por_viagem
GROUP BY mes;

-- ---------------------------------------------------------------------------
-- 3. Consumo
-- ---------------------------------------------------------------------------

-- Pergunta: algum caminhão está gastando diesel demais?
-- Compara o consumo real com o de referência do modelo do caminhão.
CREATE OR REPLACE VIEW analytics.consumo_por_caminhao AS
SELECT
    c.id                                     AS caminhao_id,
    c.placa,
    c.modelo,
    c.consumo_referencia_km_l,
    count(*)                                 AS viagens,
    sum(m.km_rodados)                        AS km_rodados,
    sum(m.litros)                            AS litros,
    round(sum(m.km_rodados) / sum(m.litros), 2) AS km_por_litro,
    round(100 * (sum(m.km_rodados) / sum(m.litros) / c.consumo_referencia_km_l - 1), 1)
                                             AS desvio_da_referencia_percentual
FROM analytics.margem_por_viagem m
JOIN staging.caminhoes c ON c.id = m.caminhao_id
GROUP BY c.id, c.placa, c.modelo, c.consumo_referencia_km_l;

-- Pergunta: o consumo de algum caminhão está piorando com o tempo?
CREATE OR REPLACE VIEW analytics.consumo_semanal_por_caminhao AS
SELECT
    m.caminhao_id,
    date_trunc('week', m.data_saida)::date   AS semana_inicio,
    count(*)                                 AS viagens,
    round(sum(m.km_rodados) / sum(m.litros), 2) AS km_por_litro
FROM analytics.margem_por_viagem m
GROUP BY m.caminhao_id, date_trunc('week', m.data_saida);

-- Pergunta: algum motorista registra mais diesel do que o caminhão gasta?
-- O consumo depende muito do caminhão (modelo, idade, defeitos), então cada
-- viagem é comparada com o consumo MEDIANO do mesmo caminhão na mesma semana.
-- indice_consumo < 1 significa que o motorista registrou mais litros que o
-- normal para aquele caminhão; abaixo de 0,85 a viagem é marcada como suspeita.
CREATE OR REPLACE VIEW analytics.consumo_por_motorista AS
WITH referencia AS (
    SELECT
        m.viagem_id,
        m.motorista_id,
        m.km_rodados,
        m.litros,
        m.km_por_litro / percentile_cont(0.5) WITHIN GROUP (ORDER BY m2.km_por_litro) AS indice_consumo
    FROM analytics.margem_por_viagem m
    JOIN analytics.margem_por_viagem m2
      ON m2.caminhao_id = m.caminhao_id
     AND date_trunc('week', m2.data_saida) = date_trunc('week', m.data_saida)
    GROUP BY m.viagem_id, m.motorista_id, m.km_rodados, m.litros, m.km_por_litro
)
SELECT
    mo.id                                    AS motorista_id,
    mo.nome,
    count(*)                                 AS viagens,
    round(sum(r.km_rodados) / sum(r.litros), 2) AS km_por_litro,
    round(avg(r.indice_consumo)::numeric, 3) AS indice_consumo_medio,
    count(*) FILTER (WHERE r.indice_consumo < 0.85) AS viagens_suspeitas
FROM referencia r
JOIN staging.motoristas mo ON mo.id = r.motorista_id
GROUP BY mo.id, mo.nome;

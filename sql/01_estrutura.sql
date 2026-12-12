-- Estrutura do banco do projeto, em três camadas (schemas):
--
--   raw        os arquivos dos sistemas de origem, do jeito que chegaram:
--              todas as colunas como texto, inclusive as linhas com erro.
--              Criada pela carga (frota/banco/carregar.py), não aqui.
--   staging    os dados já tratados pelo pipeline, com tipos, chaves e
--              regras de integridade. É a fonte das análises.
--   analytics  as visões de negócio (margem por viagem, por cliente...).
--              Será preenchida na etapa de análises em SQL.
--
-- Este script pode rodar quantas vezes for preciso: ele apaga e recria
-- as tabelas da staging (os dados são recarregados logo em seguida).

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS analytics;

DROP TABLE IF EXISTS
    staging.abastecimentos,
    staging.manutencoes,
    staging.viagens,
    staging.rotas,
    staging.caminhoes,
    staging.motoristas,
    staging.clientes,
    staging.preco_diesel_anp
CASCADE;

-- ---------------------------------------------------------------------------
-- Cadastros
-- ---------------------------------------------------------------------------

CREATE TABLE staging.rotas (
    id                 integer      PRIMARY KEY,
    origem             text         NOT NULL,
    destino            text         NOT NULL,
    distancia_ida_km   numeric(6,1) NOT NULL CHECK (distancia_ida_km > 0),
    pedagio_ida_volta  numeric(8,2) NOT NULL CHECK (pedagio_ida_volta >= 0),
    valor_motorista    numeric(8,2) NOT NULL CHECK (valor_motorista >= 0)
);

CREATE TABLE staging.caminhoes (
    id                        integer       PRIMARY KEY,
    placa                     char(7)       NOT NULL UNIQUE,
    modelo                    text          NOT NULL,
    ano                       smallint      NOT NULL,
    capacidade_tanque_litros  smallint      NOT NULL CHECK (capacidade_tanque_litros > 0),
    consumo_referencia_km_l   numeric(4,2)  NOT NULL CHECK (consumo_referencia_km_l > 0),
    valor_fipe                numeric(12,2) NOT NULL
);

CREATE TABLE staging.motoristas (
    id             integer PRIMARY KEY,
    nome           text    NOT NULL,
    data_admissao  date    NOT NULL
);

CREATE TABLE staging.clientes (
    id             integer      PRIMARY KEY,
    razao_social   text         NOT NULL,
    cnpj           char(18)     NOT NULL UNIQUE,
    cidade         text         NOT NULL,
    tarifa_por_km  numeric(6,2) NOT NULL CHECK (tarifa_por_km > 0)
);

-- ---------------------------------------------------------------------------
-- Operação
-- ---------------------------------------------------------------------------

-- tarifa_por_km, pedagio e valor_motorista são CONGELADOS na viagem:
-- se a tarifa do cliente mudar amanhã, as viagens antigas não mudam.
CREATE TABLE staging.viagens (
    id               integer       PRIMARY KEY,
    caminhao_id      integer       NOT NULL REFERENCES staging.caminhoes (id),
    motorista_id     integer       NOT NULL REFERENCES staging.motoristas (id),
    cliente_id       integer       NOT NULL REFERENCES staging.clientes (id),
    rota_id          integer       NOT NULL REFERENCES staging.rotas (id),
    data_saida       timestamp     NOT NULL,
    data_chegada     timestamp     NOT NULL,
    status           text          NOT NULL,
    tarifa_por_km    numeric(6,2)  NOT NULL,
    pedagio          numeric(8,2)  NOT NULL,
    valor_motorista  numeric(8,2)  NOT NULL,
    frete_cobrado    numeric(10,2) NOT NULL CHECK (frete_cobrado > 0),
    CHECK (data_chegada > data_saida)
);

CREATE TABLE staging.abastecimentos (
    id           integer       PRIMARY KEY,  -- id_transacao do cartão combustível
    caminhao_id  integer       NOT NULL REFERENCES staging.caminhoes (id),
    viagem_id    integer       NOT NULL UNIQUE REFERENCES staging.viagens (id),
    data         timestamp     NOT NULL,
    litros       numeric(7,2)  NOT NULL CHECK (litros > 0),
    preco_litro  numeric(6,3)  NOT NULL CHECK (preco_litro > 0),
    valor_total  numeric(10,2) NOT NULL CHECK (valor_total > 0),
    odometro_km  integer,                    -- vazio quando estava digitado errado
    posto        text          NOT NULL
);

CREATE TABLE staging.manutencoes (
    id           integer       PRIMARY KEY,  -- número da ordem de serviço
    caminhao_id  integer       NOT NULL REFERENCES staging.caminhoes (id),
    data         date          NOT NULL,
    tipo         text          NOT NULL CHECK (tipo IN ('preventiva', 'corretiva')),
    descricao    text          NOT NULL,
    valor        numeric(10,2) NOT NULL CHECK (valor >= 0),
    odometro_km  integer       NOT NULL
);

-- ---------------------------------------------------------------------------
-- Dados públicos
-- ---------------------------------------------------------------------------

CREATE TABLE staging.preco_diesel_anp (
    semana_inicio        date         NOT NULL,
    municipio            text         NOT NULL,
    preco_mediano_litro  numeric(6,3) NOT NULL,
    quantidade_postos    integer      NOT NULL,
    PRIMARY KEY (semana_inicio, municipio)
);

-- Índices para os filtros e junções mais comuns nas análises.
CREATE INDEX ON staging.viagens (data_saida);
CREATE INDEX ON staging.viagens (cliente_id);
CREATE INDEX ON staging.abastecimentos (caminhao_id, data);
CREATE INDEX ON staging.manutencoes (caminhao_id, data);

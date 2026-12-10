# Modelo de Dados

Modelo dos dados da operação da transportadora. É ele que o simulador gera
e que o pipeline carrega no banco (camadas `raw` e `staging`). O modelo
para análise (`analytics`) será derivado dele mais adiante.

## Diagrama

```mermaid
erDiagram
    CAMINHAO ||--o{ VIAGEM : realiza
    MOTORISTA ||--o{ VIAGEM : dirige
    CLIENTE ||--o{ VIAGEM : contrata
    ROTA ||--o{ VIAGEM : segue
    VIAGEM ||--o| ABASTECIMENTO : "gera (na volta)"
    CAMINHAO ||--o{ ABASTECIMENTO : recebe
    CAMINHAO ||--o{ MANUTENCAO : recebe

    CAMINHAO {
        int id PK
        string placa UK
        string modelo
        int ano
        int capacidade_tanque_litros
        float consumo_referencia_km_l
        float valor_fipe
    }
    MOTORISTA {
        int id PK
        string nome
        date data_admissao
    }
    CLIENTE {
        int id PK
        string razao_social
        string cnpj UK
        string cidade
        float tarifa_por_km
    }
    ROTA {
        int id PK
        string origem
        string destino
        float distancia_ida_km
        float pedagio_ida_volta
        float valor_motorista
    }
    VIAGEM {
        int id PK
        int caminhao_id FK
        int motorista_id FK
        int cliente_id FK
        int rota_id FK
        datetime data_saida
        datetime data_chegada
        string status
        float tarifa_por_km
        float pedagio
        float valor_motorista
        float frete_cobrado
    }
    ABASTECIMENTO {
        int id PK
        int caminhao_id FK
        int viagem_id FK
        datetime data
        float litros
        float preco_litro
        float valor_total
        int odometro_km
    }
    MANUTENCAO {
        int id PK
        int caminhao_id FK
        date data
        string tipo
        string descricao
        float valor
        int odometro_km
    }
    PRECO_DIESEL_ANP {
        date semana_inicio
        string municipio
        float preco_mediano_litro
        int quantidade_postos
    }
```

## Entidades

| Entidade | O que representa | Origem |
|---|---|---|
| `caminhao` | Os 10 caminhões da frota | Simulador (valor pela FIPE) |
| `motorista` | Os motoristas da empresa | Simulador |
| `cliente` | As empresas que contratam o frete | Simulador |
| `rota` | Santos → São Paulo, Guarulhos e Campinas | Simulador (distâncias reais aproximadas) |
| `viagem` | Uma ida e volta de um caminhão para um cliente | Simulador ("sistema de viagens") |
| `abastecimento` | Diesel abastecido ao voltar de cada viagem | Simulador ("cartão combustível") |
| `manutencao` | Serviços feitos em cada caminhão | Simulador ("planilha da oficina") |
| `preco_diesel_anp` | Preço mediano semanal do diesel S10 por município, e quantos postos entraram no cálculo | ANP (dado real) |

## Regras de negócio

Decididas em 2026-12-10.

1. **Carga fechada:** cada viagem atende um único cliente e o caminhão volta
   vazio. Km rodados = distância de ida × 2.
2. **Diesel, tanque cheio na volta:** todo caminhão completa o tanque ao voltar
   de cada viagem. Os litros abastecidos são o que a viagem consumiu
   (1 viagem → no máximo 1 abastecimento). Custo de diesel da viagem =
   `abastecimento.valor_total`.
3. **Manutenção, rateio por km no mês:** custo de manutenção da viagem =
   (manutenção do caminhão no mês ÷ km rodados pelo caminhão no mês) × km da viagem.
4. **Motorista, valor fixo por viagem:** cada rota tem um valor pago ao
   motorista por viagem.
5. **Frete** = tarifa por km × km rodados + pedágio. Cada cliente tem a sua
   tarifa por km negociada (decidido em 2026-12-10).
6. **Status da viagem:** `agendada`, `em_andamento` ou `concluida`. Só viagens
   concluídas entram no cálculo de margem.

## Decisão de modelagem: valores "congelados" na viagem

A viagem guarda uma cópia de `tarifa_por_km`, `pedagio` e `valor_motorista`,
mesmo que a rota também tenha esses valores.

Motivo: preços mudam com o tempo. Se o valor pago ao motorista da rota
Santos → Campinas subir em março, as viagens de janeiro precisam continuar
com o valor antigo. Sem a cópia, a mudança reescreveria o passado, e todas as
margens históricas ficariam erradas.

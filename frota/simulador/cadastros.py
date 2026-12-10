"""Geração dos cadastros da transportadora: rotas, caminhões, motoristas e clientes.

Os cadastros são gerados sem erros. Os erros plantados de propósito entram
nos dados de operação (viagens, abastecimentos e manutenções).
"""

import random
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from faker import Faker

from frota.simulador import config


@dataclass
class Rota:
    id: int
    origem: str
    destino: str
    distancia_ida_km: float
    pedagio_ida_volta: float
    valor_motorista: float


@dataclass
class Caminhao:
    id: int
    placa: str
    modelo: str
    ano: int
    capacidade_tanque_litros: int
    consumo_referencia_km_l: float
    valor_fipe: float


@dataclass
class Motorista:
    id: int
    nome: str
    data_admissao: date


@dataclass
class Cliente:
    id: int
    razao_social: str
    cnpj: str
    cidade: str
    tarifa_por_km: float


@dataclass
class Cadastros:
    """Agrupa todos os cadastros gerados."""

    rotas: list[Rota]
    caminhoes: list[Caminhao]
    motoristas: list[Motorista]
    clientes: list[Cliente]


# Rotas atendidas no MVP. Distâncias aproximadas a partir do Porto de Santos.
# Pedágios e valores do motorista são ilustrativos.
ROTAS = [
    Rota(1, "Santos", "São Paulo", 75, 250, 350),
    Rota(2, "Santos", "Guarulhos", 100, 280, 400),
    Rota(3, "Santos", "Campinas", 170, 300, 500),
]

# Modelos de caminhão: (modelo, tanque em litros, consumo de referência em km/l,
# valor estimado de um caminhão novo em R$). Valores aproximados: serão
# substituídos pela tabela FIPE quando ela for integrada.
MODELOS = [
    ("Volvo FH 540", 900, 2.3, 750_000),
    ("Scania R 450", 700, 2.5, 650_000),
    ("Mercedes-Benz Actros 2651", 800, 2.4, 680_000),
    ("DAF XF 530", 800, 2.4, 640_000),
    ("Volkswagen Meteor 28.460", 600, 2.6, 560_000),
]

# Quanto um caminhão perde de valor por ano de uso (estimativa).
DEPRECIACAO_ANUAL = 0.06

SUFIXOS_EMPRESA = [
    "Importadora Ltda",
    "Comércio Exterior S.A.",
    "Distribuidora Ltda",
    "Indústria e Comércio Ltda",
    "Logística S.A.",
]


def gerar_rotas() -> list[Rota]:
    """Devolve as rotas fixas do MVP."""
    return list(ROTAS)


def gerar_caminhoes(rng: random.Random, fake: Faker) -> list[Caminhao]:
    """Gera os caminhões da frota, com modelo, ano e valor estimado."""
    caminhoes = []
    for id_caminhao in range(1, config.NUM_CAMINHOES + 1):
        modelo, tanque, consumo, valor_novo = rng.choice(MODELOS)
        ano = rng.randint(2018, 2025)
        idade = config.ANO_REFERENCIA - ano
        valor_fipe = round(valor_novo * (1 - DEPRECIACAO_ANUAL) ** idade, 2)
        caminhoes.append(
            Caminhao(
                id=id_caminhao,
                placa=fake.unique.license_plate().replace("-", ""),
                modelo=modelo,
                ano=ano,
                capacidade_tanque_litros=tanque,
                consumo_referencia_km_l=consumo,
                valor_fipe=valor_fipe,
            )
        )
    return caminhoes


def gerar_motoristas(rng: random.Random, fake: Faker) -> list[Motorista]:
    """Gera os motoristas, com data de admissão entre 2015 e 2025."""
    inicio = date(2015, 1, 1)
    dias_possiveis = (date(2025, 12, 31) - inicio).days
    return [
        Motorista(
            id=id_motorista,
            nome=fake.unique.name(),
            data_admissao=inicio + timedelta(days=rng.randint(0, dias_possiveis)),
        )
        for id_motorista in range(1, config.NUM_MOTORISTAS + 1)
    ]


def gerar_clientes(
    rng: random.Random, fake: Faker, rotas: list[Rota]
) -> list[Cliente]:
    """Gera os clientes, cada um numa cidade atendida e com tarifa negociada."""
    cidades = [rota.destino for rota in rotas]
    clientes = []
    for id_cliente in range(1, config.NUM_CLIENTES + 1):
        tarifa = rng.uniform(config.TARIFA_MINIMA_POR_KM, config.TARIFA_MAXIMA_POR_KM)
        clientes.append(
            Cliente(
                id=id_cliente,
                razao_social=f"{fake.unique.last_name()} {rng.choice(SUFIXOS_EMPRESA)}",
                cnpj=fake.unique.cnpj(),
                cidade=rng.choice(cidades),
                tarifa_por_km=round(tarifa, 2),
            )
        )
    return clientes


def gerar_cadastros(semente: int = config.SEMENTE) -> Cadastros:
    """Gera todos os cadastros. A mesma semente sempre gera os mesmos dados."""
    rng = random.Random(semente)
    fake = Faker("pt_BR")
    fake.seed_instance(semente)

    rotas = gerar_rotas()
    return Cadastros(
        rotas=rotas,
        caminhoes=gerar_caminhoes(rng, fake),
        motoristas=gerar_motoristas(rng, fake),
        clientes=gerar_clientes(rng, fake, rotas),
    )


def salvar_cadastros(cadastros: Cadastros, pasta: Path = config.PASTA_SAIDA) -> None:
    """Salva cada cadastro num arquivo CSV, imitando a exportação de um sistema."""
    pasta.mkdir(parents=True, exist_ok=True)
    tabelas = {
        "rotas": cadastros.rotas,
        "caminhoes": cadastros.caminhoes,
        "motoristas": cadastros.motoristas,
        "clientes": cadastros.clientes,
    }
    for nome, registros in tabelas.items():
        tabela = pd.DataFrame([asdict(registro) for registro in registros])
        tabela.to_csv(pasta / f"{nome}.csv", index=False, encoding="utf-8")

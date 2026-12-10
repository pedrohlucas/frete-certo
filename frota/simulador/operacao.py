"""Simulação da operação da transportadora: viagens, abastecimentos e manutenções.

Os dados gerados aqui são a VERDADE: limpos e coerentes. Os erros de
qualidade entram depois, só nos arquivos exportados (ver erros.py).

Regras de negócio aplicadas (docs/modelo-de-dados.md):
- carga fechada: cada viagem atende um cliente, e o caminhão volta vazio;
- tanque cheio na volta: o caminhão abastece em Santos ao terminar a viagem;
- motorista recebe um valor fixo por viagem, definido pela rota;
- cada cliente tem a sua tarifa por km.
"""

import random
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

from frota.negocio.frete import calcular_frete, calcular_km_rodados
from frota.simulador import config
from frota.simulador.cadastros import Cadastros, Caminhao

# Chave: (segunda-feira da semana, município). Valor: preço do litro.
TabelaPrecos = dict[tuple[date, str], float]


@dataclass
class Viagem:
    id: int
    caminhao_id: int
    motorista_id: int
    cliente_id: int
    rota_id: int
    data_saida: datetime
    data_chegada: datetime
    status: str
    tarifa_por_km: float
    pedagio: float
    valor_motorista: float
    frete_cobrado: float


@dataclass
class Abastecimento:
    id: int
    caminhao_id: int
    viagem_id: int
    data: datetime
    litros: float
    preco_litro: float
    valor_total: float
    odometro_km: int


@dataclass
class Manutencao:
    id: int
    caminhao_id: int
    data: date
    tipo: str  # "preventiva" ou "corretiva"
    descricao: str
    valor: float
    odometro_km: int


@dataclass
class Operacao:
    """Tudo o que aconteceu no período simulado."""

    viagens: list[Viagem]
    abastecimentos: list[Abastecimento]
    manutencoes: list[Manutencao]


@dataclass
class EstadoCaminhao:
    """O que o simulador precisa lembrar de cada caminhão de um dia para o outro."""

    odometro_km: int
    fator_consumo: float  # cada caminhão consome um pouco diferente da referência
    parado_ate: date | None = None  # dia até o qual fica na oficina


SERVICOS_CORRETIVOS = [
    "Troca de pneus",
    "Reparo no sistema de freios",
    "Troca de embreagem",
    "Reparo elétrico",
    "Reparo na suspensão",
    "Troca de bateria",
]


def _ao_minuto(momento: datetime) -> datetime:
    """Descarta segundos e microssegundos: sistemas reais registram até o minuto."""
    return momento.replace(second=0, microsecond=0)


def carregar_precos_diesel(caminho: Path = config.ARQUIVO_PRECOS_DIESEL) -> TabelaPrecos:
    """Lê os preços semanais gerados pelo extrator da ANP."""
    if not caminho.exists():
        raise FileNotFoundError(
            f"{caminho} não existe. Rode antes: python -m frota.pipeline.extrair_anp"
        )
    tabela = pd.read_csv(caminho, parse_dates=["semana_inicio"])
    return {
        (linha.semana_inicio.date(), linha.municipio): float(linha.preco_mediano_litro)
        for linha in tabela.itertuples()
    }


def preco_da_semana(precos: TabelaPrecos, dia: date, municipio: str) -> float:
    """Devolve o preço do diesel na semana de um dia (a semana começa na segunda)."""
    segunda = dia - timedelta(days=dia.weekday())
    try:
        return precos[(segunda, municipio)]
    except KeyError:
        raise KeyError(f"Sem preço de diesel para {municipio} na semana de {segunda}.") from None


def simular_operacao(
    cadastros: Cadastros, precos: TabelaPrecos, semente: int = config.SEMENTE
) -> Operacao:
    """Simula dia a dia a operação da frota no período coberto pelos preços."""
    rng = random.Random(semente)

    semanas = sorted(
        semana for (semana, municipio) in precos if municipio == config.CIDADE_ABASTECIMENTO
    )
    if not semanas:
        raise ValueError(f"Não há preços de diesel para {config.CIDADE_ABASTECIMENTO}.")
    inicio, fim = semanas[0], semanas[-1] + timedelta(days=6)

    rota_por_cidade = {rota.destino: rota for rota in cadastros.rotas}
    clientes = cadastros.clientes
    # Alguns clientes contratam muito mais fretes que outros.
    demanda_dos_clientes = [rng.randint(1, 5) for _ in clientes]

    estados = {
        caminhao.id: EstadoCaminhao(
            odometro_km=(config.ANO_REFERENCIA - caminhao.ano) * 100_000
            + rng.randint(0, 20_000),
            fator_consumo=rng.uniform(0.95, 1.03),
        )
        for caminhao in cadastros.caminhoes
    }

    viagens: list[Viagem] = []
    abastecimentos: list[Abastecimento] = []
    manutencoes: list[Manutencao] = []

    dia = inicio
    while dia <= fim:
        if dia.weekday() in config.DIAS_DE_OPERACAO:
            motoristas_livres = list(cadastros.motoristas)
            rng.shuffle(motoristas_livres)

            for caminhao in cadastros.caminhoes:
                estado = estados[caminhao.id]
                if estado.parado_ate is not None and dia <= estado.parado_ate:
                    continue
                if rng.random() < config.PROBABILIDADE_DIA_PARADO:
                    continue

                motorista = motoristas_livres.pop()
                cliente = rng.choices(clientes, weights=demanda_dos_clientes)[0]
                rota = rota_por_cidade[cliente.cidade]
                km_rodados = calcular_km_rodados(rota.distancia_ida_km)

                saida = _ao_minuto(
                    datetime.combine(dia, datetime.min.time())
                    + timedelta(hours=rng.uniform(*config.HORA_SAIDA))
                )
                horas = (
                    km_rodados / config.VELOCIDADE_MEDIA_KMH
                    + rng.uniform(*config.HORAS_ESPERA_TERMINAL)
                    + rng.uniform(*config.HORAS_DESCARGA)
                )
                chegada = _ao_minuto(saida + timedelta(hours=horas))

                viagem = Viagem(
                    id=len(viagens) + 1,
                    caminhao_id=caminhao.id,
                    motorista_id=motorista.id,
                    cliente_id=cliente.id,
                    rota_id=rota.id,
                    data_saida=saida,
                    data_chegada=chegada,
                    status="concluida",
                    tarifa_por_km=cliente.tarifa_por_km,
                    pedagio=rota.pedagio_ida_volta,
                    valor_motorista=rota.valor_motorista,
                    frete_cobrado=round(
                        calcular_frete(
                            rota.distancia_ida_km, cliente.tarifa_por_km, rota.pedagio_ida_volta
                        ),
                        2,
                    ),
                )
                viagens.append(viagem)

                odometro_antes = estado.odometro_km
                estado.odometro_km += int(km_rodados)

                abastecimentos.append(
                    _abastecer(
                        rng, caminhao, estado, viagem, motorista.id, km_rodados,
                        precos, progresso=(dia - inicio).days / max(1, (fim - inicio).days),
                        id_abastecimento=len(abastecimentos) + 1,
                    )
                )

                manutencoes.extend(
                    _manutencoes_da_viagem(
                        rng, caminhao, estado, odometro_antes, chegada,
                        proximo_id=len(manutencoes) + 1,
                    )
                )
        dia += timedelta(days=1)

    return Operacao(viagens, abastecimentos, manutencoes)


def _abastecer(
    rng: random.Random,
    caminhao: Caminhao,
    estado: EstadoCaminhao,
    viagem: Viagem,
    motorista_id: int,
    km_rodados: float,
    precos: TabelaPrecos,
    progresso: float,
    id_abastecimento: int,
) -> Abastecimento:
    """Tanque cheio na volta: abastece exatamente o que a viagem consumiu.

    Anomalias plantadas: o caminhão com defeito consome cada vez mais, e o
    motorista fraudador às vezes registra mais litros do que abasteceu.
    """
    consumo_km_l = (
        caminhao.consumo_referencia_km_l * estado.fator_consumo * rng.uniform(0.97, 1.03)
    )
    if caminhao.id == config.CAMINHAO_COM_DEFEITO:
        consumo_km_l *= 1 - config.PIORA_MAXIMA_DO_CONSUMO * progresso

    litros = km_rodados / consumo_km_l
    if motorista_id == config.MOTORISTA_FRAUDADOR and rng.random() < config.PROBABILIDADE_FRAUDE:
        litros *= rng.uniform(*config.EXCESSO_DE_LITROS_NA_FRAUDE)
    litros = round(litros, 2)

    data = _ao_minuto(viagem.data_chegada + timedelta(hours=rng.uniform(0.2, 0.6)))
    preco_anp = preco_da_semana(precos, data.date(), config.CIDADE_ABASTECIMENTO)
    variacao = config.VARIACAO_PRECO_POSTO
    preco_litro = round(preco_anp * rng.uniform(1 - variacao, 1 + variacao), 2)

    return Abastecimento(
        id=id_abastecimento,
        caminhao_id=caminhao.id,
        viagem_id=viagem.id,
        data=data,
        litros=litros,
        preco_litro=preco_litro,
        valor_total=round(litros * preco_litro, 2),
        odometro_km=estado.odometro_km,
    )


def _manutencoes_da_viagem(
    rng: random.Random,
    caminhao: Caminhao,
    estado: EstadoCaminhao,
    odometro_antes: int,
    chegada: datetime,
    proximo_id: int,
) -> list[Manutencao]:
    """Gera as manutenções que acontecem depois de uma viagem.

    - Preventiva: sempre que o odômetro passa de um múltiplo de 20.000 km.
    - Corretiva: aleatória; deixa o caminhão parado no dia seguinte.
    """
    manutencoes = []
    intervalo = config.KM_ENTRE_PREVENTIVAS
    if odometro_antes // intervalo < estado.odometro_km // intervalo:
        manutencoes.append(
            Manutencao(
                id=proximo_id,
                caminhao_id=caminhao.id,
                data=chegada.date(),
                tipo="preventiva",
                descricao="Revisão preventiva (óleo, filtros e lubrificação)",
                valor=round(rng.uniform(*config.CUSTO_PREVENTIVA), 2),
                odometro_km=estado.odometro_km,
            )
        )

    chance = config.PROBABILIDADE_CORRETIVA_POR_VIAGEM
    if caminhao.id == config.CAMINHAO_COM_DEFEITO:
        chance *= config.MULTIPLICADOR_CORRETIVA_DEFEITO
    if rng.random() < chance:
        manutencoes.append(
            Manutencao(
                id=proximo_id + len(manutencoes),
                caminhao_id=caminhao.id,
                data=chegada.date(),
                tipo="corretiva",
                descricao=rng.choice(SERVICOS_CORRETIVOS),
                valor=round(rng.uniform(*config.CUSTO_CORRETIVA), 2),
                odometro_km=estado.odometro_km,
            )
        )
        estado.parado_ate = chegada.date() + timedelta(days=1)
    return manutencoes

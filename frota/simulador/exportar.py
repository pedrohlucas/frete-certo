"""Exportação da operação no formato de cada "sistema de origem" da empresa.

Na vida real, cada área da transportadora usa um sistema diferente, e cada
sistema exporta os dados do seu jeito. Para o pipeline ter um desafio
realista, imitamos três sistemas:

| Arquivo            | Sistema que imita            | Jeito de exportar                              |
|--------------------|------------------------------|------------------------------------------------|
| viagens.csv        | Sistema de viagens (TMS)     | Separador ",", datas ISO, IDs internos         |
| abastecimentos.csv | Cartão combustível           | Separador ";", vírgula decimal, Latin-1, placa |
| manutencoes.csv    | Planilha da oficina          | Separador ";", valores "R$ 1.234,56", placa    |

O cartão combustível e a oficina não conhecem os IDs internos da empresa:
eles identificam o caminhão pela placa, e o cartão não sabe a qual viagem o
abastecimento pertence. Ligar essas informações é trabalho do pipeline.
"""

import random
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from frota.simulador import config
from frota.simulador.cadastros import Cadastros
from frota.simulador.operacao import Operacao

# Como cada sistema grava o arquivo: separador e codificação.
FORMATO_DOS_ARQUIVOS = {
    "viagens": {"sep": ",", "encoding": "utf-8"},
    "abastecimentos": {"sep": ";", "encoding": "latin-1"},
    "manutencoes": {"sep": ";", "encoding": "utf-8"},
}

# Na planilha da oficina, cada mecânico escreve o tipo de um jeito.
GRAFIAS_DO_TIPO = {
    "preventiva": ["Preventiva", "PREVENTIVA", "preventiva ", "Prev."],
    "corretiva": ["Corretiva", "CORRETIVA", "corretiva", "Corr."],
}


def numero_br(valor: float, casas: int) -> str:
    """Formata um número no padrão brasileiro, sem milhar: 6.19 vira "6,19"."""
    return f"{valor:.{casas}f}".replace(".", ",")


def moeda_br(valor: float) -> str:
    """Formata um valor em reais: 3200.5 vira "R$ 3.200,50"."""
    texto = f"{abs(valor):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    sinal = "-" if valor < 0 else ""
    return f"{sinal}R$ {texto}"


def montar_arquivos_de_origem(
    operacao: Operacao, cadastros: Cadastros, rng: random.Random
) -> dict[str, pd.DataFrame]:
    """Converte a operação nos três arquivos, como cada sistema os exportaria.

    Todos os valores saem como texto, exatamente como estariam no arquivo.
    """
    placa_do_caminhao = {caminhao.id: caminhao.placa for caminhao in cadastros.caminhoes}

    viagens = pd.DataFrame([asdict(viagem) for viagem in operacao.viagens])
    for coluna in ["data_saida", "data_chegada"]:
        viagens[coluna] = viagens[coluna].dt.strftime("%Y-%m-%d %H:%M:%S")
    viagens = viagens.astype(str)

    abastecimentos = pd.DataFrame(
        {
            "id_transacao": [str(100_000 + a.id) for a in operacao.abastecimentos],
            "data_hora": [a.data.strftime("%d/%m/%Y %H:%M") for a in operacao.abastecimentos],
            "placa": [placa_do_caminhao[a.caminhao_id] for a in operacao.abastecimentos],
            "posto": [rng.choice(config.POSTOS_CONVENIADOS) for _ in operacao.abastecimentos],
            "municipio": config.CIDADE_ABASTECIMENTO,
            "litros": [numero_br(a.litros, 2) for a in operacao.abastecimentos],
            "preco_litro": [numero_br(a.preco_litro, 2) for a in operacao.abastecimentos],
            "valor_total": [numero_br(a.valor_total, 2) for a in operacao.abastecimentos],
            "odometro": [str(a.odometro_km) for a in operacao.abastecimentos],
        }
    )

    manutencoes = pd.DataFrame(
        {
            "os": [str(5_000 + m.id) for m in operacao.manutencoes],
            "data": [m.data.strftime("%d/%m/%Y") for m in operacao.manutencoes],
            "placa": [placa_do_caminhao[m.caminhao_id] for m in operacao.manutencoes],
            "tipo": [rng.choice(GRAFIAS_DO_TIPO[m.tipo]) for m in operacao.manutencoes],
            "servico": [m.descricao for m in operacao.manutencoes],
            "valor": [moeda_br(m.valor) for m in operacao.manutencoes],
            "km": [str(m.odometro_km) for m in operacao.manutencoes],
        },
        columns=["os", "data", "placa", "tipo", "servico", "valor", "km"],
    )

    return {"viagens": viagens, "abastecimentos": abastecimentos, "manutencoes": manutencoes}


def salvar_arquivos_de_origem(
    arquivos: dict[str, pd.DataFrame], pasta: Path = config.PASTA_SAIDA
) -> None:
    """Grava cada arquivo com o separador e a codificação do sistema de origem."""
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, tabela in arquivos.items():
        formato = FORMATO_DOS_ARQUIVOS[nome]
        tabela.to_csv(
            pasta / f"{nome}.csv", index=False, sep=formato["sep"], encoding=formato["encoding"]
        )


def salvar_gabarito(
    operacao: Operacao, erros: pd.DataFrame, pasta: Path = config.PASTA_GABARITO
) -> None:
    """Grava a verdade (dados limpos) e a lista de erros plantados.

    Serve para AVALIAR o pipeline depois: o pipeline nunca lê esta pasta.
    """
    pasta.mkdir(parents=True, exist_ok=True)
    tabelas_verdadeiras = {
        "verdade_viagens": operacao.viagens,
        "verdade_abastecimentos": operacao.abastecimentos,
        "verdade_manutencoes": operacao.manutencoes,
    }
    for nome, registros in tabelas_verdadeiras.items():
        pd.DataFrame([asdict(registro) for registro in registros]).to_csv(
            pasta / f"{nome}.csv", index=False, encoding="utf-8"
        )
    erros.to_csv(pasta / "erros_plantados.csv", index=False, encoding="utf-8")

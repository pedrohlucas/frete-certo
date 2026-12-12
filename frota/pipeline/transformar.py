"""Validação e transformação dos arquivos brutos da operação.

Cada função `tratar_*` recebe um arquivo bruto (todas as colunas como texto,
exatamente como vieram do sistema de origem) e devolve:

- a tabela LIMPA, com os tipos certos e no formato do modelo de dados;
- a QUARENTENA: linhas que não dá para corrigir com segurança e precisam
  de alguém para conferir;
- a lista de PROBLEMAS encontrados, com o que foi feito com cada um.

Política de tratamento (decidida pelo usuário em 2026-12-12):

| Problema                   | Ação                                              |
|----------------------------|---------------------------------------------------|
| duplicado                  | removido (fica a primeira ocorrência)             |
| placa_mal_formatada        | corrigido (padroniza para ABC1D23)                |
| placa_inexistente          | quarentena                                        |
| data_formato_diferente     | corrigido (aceita o formato ISO)                  |
| litros_ausente             | corrigido (litros = valor total ÷ preço do litro) |
| odometro_digitado_errado   | campo apagado (o abastecimento continua)          |
| chegada_antes_da_saida     | corrigido (destroca as datas)                     |
| valor_negativo             | quarentena (pode ser um estorno de verdade)       |
"""

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import pandas as pd

CORRIGIDO = "corrigido"
REMOVIDO = "removido"
QUARENTENA = "quarentena"
CAMPO_APAGADO = "campo_apagado"

FORMATOS_DATA_HORA_CARTAO = ["%d/%m/%Y %H:%M"]  # formato oficial do cartão
FORMATOS_DATA_HORA_ALTERNATIVOS = ["%Y-%m-%d %H:%M"]  # aceito, mas registrado

# Um abastecimento pertence à viagem do mesmo caminhão que terminou até 3h antes.
TOLERANCIA_ABASTECIMENTO = timedelta(hours=3)

# Odômetro menor que a metade da mediana do caminhão é erro de digitação
# (um dígito a menos divide o número por 10).
LIMITE_ODOMETRO = 0.5

COLUNAS_VIAGENS = [
    "id", "caminhao_id", "motorista_id", "cliente_id", "rota_id", "data_saida",
    "data_chegada", "status", "tarifa_por_km", "pedagio", "valor_motorista", "frete_cobrado",
]
COLUNAS_ABASTECIMENTOS = [
    "id", "caminhao_id", "viagem_id", "data", "litros", "preco_litro",
    "valor_total", "odometro_km", "posto",
]
COLUNAS_MANUTENCOES = ["id", "caminhao_id", "data", "tipo", "descricao", "valor", "odometro_km"]


@dataclass
class Problema:
    tabela: str
    identificador: str
    tipo: str
    acao: str
    detalhe: str = ""


@dataclass
class ResultadoTabela:
    limpa: pd.DataFrame
    quarentena: pd.DataFrame
    problemas: list[Problema] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Conversões de texto
# ---------------------------------------------------------------------------


def normalizar_placa(texto: str) -> str:
    """Padroniza a placa: "abc-1d23" vira "ABC1D23"."""
    return re.sub(r"[^A-Z0-9]", "", texto.upper())


def converter_numero_br(texto: str) -> float | None:
    """Converte "1.234,56" em 1234.56. Texto vazio vira None."""
    texto = texto.strip()
    if not texto:
        return None
    return float(texto.replace(".", "").replace(",", "."))


def converter_moeda_br(texto: str) -> float | None:
    """Converte "R$ 1.234,56" em 1234.56 e "-R$ 10,00" em -10.0."""
    texto = texto.strip()
    negativo = texto.startswith("-")
    numero = converter_numero_br(texto.lstrip("-").replace("R$", ""))
    if numero is None:
        return None
    return -numero if negativo else numero


def converter_data_hora(texto: str) -> tuple[datetime | None, bool]:
    """Converte a data e hora do cartão combustível.

    Returns:
        (data, veio_em_formato_alternativo). A data é None se nenhum formato serviu.
    """
    for formatos, alternativo in [
        (FORMATOS_DATA_HORA_CARTAO, False),
        (FORMATOS_DATA_HORA_ALTERNATIVOS, True),
    ]:
        for formato in formatos:
            try:
                return datetime.strptime(texto.strip(), formato), alternativo
            except ValueError:
                continue
    return None, False


def padronizar_tipo_manutencao(texto: str) -> str | None:
    """"PREVENTIVA", "Prev." e "preventiva " viram "preventiva". Desconhecido vira None."""
    texto = texto.strip().lower()
    if texto.startswith("prev"):
        return "preventiva"
    if texto.startswith("corr"):
        return "corretiva"
    return None


# ---------------------------------------------------------------------------
# Regras comuns
# ---------------------------------------------------------------------------


def _remover_duplicados(
    registros: list[dict], tabela: str, coluna_id: str
) -> tuple[list[dict], list[Problema]]:
    """Mantém só a primeira ocorrência de cada identificador."""
    vistos, unicos, problemas = set(), [], []
    for registro in registros:
        identificador = registro[coluna_id]
        if identificador in vistos:
            problemas.append(Problema(tabela, identificador, "duplicado", REMOVIDO))
            continue
        vistos.add(identificador)
        unicos.append(registro)
    return unicos, problemas


def _resolver_placa(
    registro: dict, tabela: str, coluna_id: str, placa_para_id: dict[str, int]
) -> tuple[int | None, list[Problema]]:
    """Descobre o caminhão pela placa. None se a placa não é da frota."""
    problemas = []
    original = registro["placa"]
    placa = normalizar_placa(original)
    if placa != original:
        problemas.append(
            Problema(tabela, registro[coluna_id], "placa_mal_formatada", CORRIGIDO, f"{original} → {placa}")
        )
    caminhao_id = placa_para_id.get(placa)
    if caminhao_id is None:
        problemas.append(
            Problema(tabela, registro[coluna_id], "placa_inexistente", QUARENTENA, placa)
        )
    return caminhao_id, problemas


def _quarentena(registro: dict, motivo: str) -> dict:
    return {**registro, "motivo": motivo}


# ---------------------------------------------------------------------------
# Viagens (sistema de viagens)
# ---------------------------------------------------------------------------


def tratar_viagens(bruto: pd.DataFrame) -> ResultadoTabela:
    registros, problemas = _remover_duplicados(bruto.to_dict("records"), "viagens", "id")
    limpas = []
    for registro in registros:
        saida = datetime.fromisoformat(registro["data_saida"])
        chegada = datetime.fromisoformat(registro["data_chegada"])
        if chegada < saida:
            saida, chegada = chegada, saida
            problemas.append(
                Problema("viagens", registro["id"], "chegada_antes_da_saida", CORRIGIDO, "datas destrocadas")
            )
        limpas.append(
            {
                "id": int(registro["id"]),
                "caminhao_id": int(registro["caminhao_id"]),
                "motorista_id": int(registro["motorista_id"]),
                "cliente_id": int(registro["cliente_id"]),
                "rota_id": int(registro["rota_id"]),
                "data_saida": saida,
                "data_chegada": chegada,
                "status": registro["status"],
                "tarifa_por_km": float(registro["tarifa_por_km"]),
                "pedagio": float(registro["pedagio"]),
                "valor_motorista": float(registro["valor_motorista"]),
                "frete_cobrado": float(registro["frete_cobrado"]),
            }
        )
    return ResultadoTabela(
        pd.DataFrame(limpas, columns=COLUNAS_VIAGENS),
        pd.DataFrame(columns=[*bruto.columns, "motivo"]),
        problemas,
    )


# ---------------------------------------------------------------------------
# Abastecimentos (cartão combustível)
# ---------------------------------------------------------------------------


def tratar_abastecimentos(
    bruto: pd.DataFrame, placa_para_id: dict[str, int], viagens: pd.DataFrame
) -> ResultadoTabela:
    """Limpa os abastecimentos e liga cada um à sua viagem.

    `viagens` precisa ser a tabela de viagens JÁ LIMPA (datas corrigidas).
    """
    tabela_nome = "abastecimentos"
    registros, problemas = _remover_duplicados(bruto.to_dict("records"), tabela_nome, "id_transacao")
    limpos, quarentena = [], []

    for registro in registros:
        identificador = registro["id_transacao"]

        caminhao_id, problemas_placa = _resolver_placa(registro, tabela_nome, "id_transacao", placa_para_id)
        problemas += problemas_placa
        if caminhao_id is None:
            quarentena.append(_quarentena(registro, "placa_inexistente"))
            continue

        data, formato_alternativo = converter_data_hora(registro["data_hora"])
        if data is None:
            problemas.append(Problema(tabela_nome, identificador, "data_invalida", QUARENTENA))
            quarentena.append(_quarentena(registro, "data_invalida"))
            continue
        if formato_alternativo:
            problemas.append(
                Problema(tabela_nome, identificador, "data_formato_diferente", CORRIGIDO, registro["data_hora"])
            )

        preco = converter_numero_br(registro["preco_litro"])
        valor = converter_numero_br(registro["valor_total"])
        if preco is None or valor is None or preco <= 0:
            problemas.append(Problema(tabela_nome, identificador, "valor_invalido", QUARENTENA))
            quarentena.append(_quarentena(registro, "valor_invalido"))
            continue

        litros = converter_numero_br(registro["litros"])
        if litros is None:
            litros = round(valor / preco, 2)
            problemas.append(
                Problema(tabela_nome, identificador, "litros_ausente", CORRIGIDO, f"recalculado: {litros}")
            )

        odometro = registro["odometro"].strip()
        limpos.append(
            {
                "id": int(identificador),
                "caminhao_id": caminhao_id,
                "data": data,
                "litros": litros,
                "preco_litro": preco,
                "valor_total": valor,
                "odometro_km": int(odometro) if odometro.isdigit() else None,
                "posto": registro["posto"],
            }
        )

    tabela = pd.DataFrame(limpos)
    tabela["odometro_km"] = tabela["odometro_km"].astype("Int64")
    tabela, problemas_odometro = _apagar_odometros_suspeitos(tabela, tabela_nome)
    problemas += problemas_odometro

    tabela, sem_viagem = _ligar_a_viagens(tabela, viagens)
    for linha in sem_viagem.itertuples():
        problemas.append(Problema(tabela_nome, str(linha.id), "abastecimento_sem_viagem", QUARENTENA))
    quarentena += [{"id_transacao": str(linha.id), "motivo": "abastecimento_sem_viagem"} for linha in sem_viagem.itertuples()]

    return ResultadoTabela(
        tabela[COLUNAS_ABASTECIMENTOS],
        pd.DataFrame(quarentena, columns=[*bruto.columns, "motivo"]),
        problemas,
    )


def _apagar_odometros_suspeitos(
    tabela: pd.DataFrame, tabela_nome: str
) -> tuple[pd.DataFrame, list[Problema]]:
    """Apaga o odômetro muito abaixo do padrão do próprio caminhão."""
    mediana = tabela.groupby("caminhao_id")["odometro_km"].transform("median")
    suspeito = tabela["odometro_km"] < LIMITE_ODOMETRO * mediana
    suspeito = suspeito.fillna(False).astype(bool)
    problemas = [
        Problema(tabela_nome, str(linha.id), "odometro_digitado_errado", CAMPO_APAGADO, str(linha.odometro_km))
        for linha in tabela[suspeito].itertuples()
    ]
    tabela = tabela.copy()
    tabela.loc[suspeito, "odometro_km"] = pd.NA
    return tabela, problemas


def _ligar_a_viagens(
    abastecimentos: pd.DataFrame, viagens: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Liga cada abastecimento à viagem do mesmo caminhão que acabou de chegar.

    Regra do tanque cheio na volta: o abastecimento acontece logo depois da
    chegada. Usamos merge_asof, que para cada abastecimento procura a última
    chegada ANTERIOR do mesmo caminhão, dentro da tolerância.
    """
    chegadas = (
        viagens[["id", "caminhao_id", "data_chegada"]]
        .rename(columns={"id": "viagem_id"})
        .sort_values("data_chegada")
    )
    ligados = pd.merge_asof(
        abastecimentos.sort_values("data"),
        chegadas,
        left_on="data",
        right_on="data_chegada",
        by="caminhao_id",
        direction="backward",
        tolerance=TOLERANCIA_ABASTECIMENTO,
    )
    sem_viagem = ligados[ligados["viagem_id"].isna()]
    com_viagem = ligados[ligados["viagem_id"].notna()].copy()
    com_viagem["viagem_id"] = com_viagem["viagem_id"].astype(int)
    return com_viagem.sort_values("id", ignore_index=True), sem_viagem


# ---------------------------------------------------------------------------
# Manutenções (planilha da oficina)
# ---------------------------------------------------------------------------


def tratar_manutencoes(bruto: pd.DataFrame, placa_para_id: dict[str, int]) -> ResultadoTabela:
    tabela_nome = "manutencoes"
    registros, problemas = _remover_duplicados(bruto.to_dict("records"), tabela_nome, "os")
    limpas, quarentena = [], []

    for registro in registros:
        identificador = registro["os"]

        caminhao_id, problemas_placa = _resolver_placa(registro, tabela_nome, "os", placa_para_id)
        problemas += problemas_placa
        if caminhao_id is None:
            quarentena.append(_quarentena(registro, "placa_inexistente"))
            continue

        tipo = padronizar_tipo_manutencao(registro["tipo"])
        if tipo is None:
            problemas.append(Problema(tabela_nome, identificador, "tipo_desconhecido", QUARENTENA, registro["tipo"]))
            quarentena.append(_quarentena(registro, "tipo_desconhecido"))
            continue

        valor = converter_moeda_br(registro["valor"])
        if valor is None or valor < 0:
            problemas.append(Problema(tabela_nome, identificador, "valor_negativo", QUARENTENA, registro["valor"]))
            quarentena.append(_quarentena(registro, "valor_negativo"))
            continue

        limpas.append(
            {
                "id": int(identificador),
                "caminhao_id": caminhao_id,
                "data": datetime.strptime(registro["data"].strip(), "%d/%m/%Y").date(),
                "tipo": tipo,
                "descricao": registro["servico"],
                "valor": valor,
                "odometro_km": int(registro["km"]),
            }
        )

    return ResultadoTabela(
        pd.DataFrame(limpas, columns=COLUNAS_MANUTENCOES),
        pd.DataFrame(quarentena, columns=[*bruto.columns, "motivo"]),
        problemas,
    )

"""Erros de qualidade plantados de propósito nos arquivos exportados.

Cada erro imita algo que acontece de verdade em empresas: alguém digita a
placa de outro jeito, o sistema exporta uma linha duas vezes, um campo fica
em branco. Cada erro plantado é anotado num gabarito, para depois medirmos
quantos o pipeline encontrou (critério de aceite 5: pelo menos 90%).

| Arquivo        | Tipo de erro               | O que acontece                                  |
|----------------|----------------------------|-------------------------------------------------|
| viagens        | chegada_antes_da_saida     | Datas de saída e chegada trocadas               |
| abastecimentos | placa_mal_formatada        | "ABC1D23" vira "abc-1d23"                       |
| abastecimentos | litros_ausente             | Campo de litros em branco                       |
| abastecimentos | odometro_digitado_errado   | Um dígito a menos: 807823 vira 80782            |
| abastecimentos | data_formato_diferente     | "05/01/2026 18:32" vira "2026-01-05 18:32"      |
| abastecimentos | duplicado                  | A mesma transação aparece duas vezes            |
| manutencoes    | placa_inexistente          | Placa que não é de nenhum caminhão da frota     |
| manutencoes    | valor_negativo             | "R$ 3.200,50" vira "-R$ 3.200,50"               |
| manutencoes    | duplicado                  | A mesma ordem de serviço aparece duas vezes     |
"""

import random
from collections.abc import Callable

import pandas as pd

from frota.simulador import config

# Um "estragador" recebe uma linha (como dicionário de textos) e a estraga.
Estragador = Callable[[dict, random.Random], None]


def _trocar_datas(linha: dict, rng: random.Random) -> None:
    linha["data_saida"], linha["data_chegada"] = linha["data_chegada"], linha["data_saida"]


def _placa_mal_formatada(linha: dict, rng: random.Random) -> None:
    placa = linha["placa"]
    linha["placa"] = f"{placa[:3]}-{placa[3:]}".lower()


def _apagar_litros(linha: dict, rng: random.Random) -> None:
    linha["litros"] = ""


def _odometro_com_digito_a_menos(linha: dict, rng: random.Random) -> None:
    linha["odometro"] = linha["odometro"][:-1]


def _data_em_formato_iso(linha: dict, rng: random.Random) -> None:
    data, hora = linha["data_hora"].split(" ")
    dia, mes, ano = data.split("/")
    linha["data_hora"] = f"{ano}-{mes}-{dia} {hora}"


def _valor_negativo(linha: dict, rng: random.Random) -> None:
    linha["valor"] = "-" + linha["valor"]


def _placa_inexistente(placas_da_frota: set[str]) -> Estragador:
    """Troca o último dígito da placa até ela não ser de nenhum caminhão da frota."""

    def estragar(linha: dict, rng: random.Random) -> None:
        placa = linha["placa"]
        while placa in placas_da_frota:
            placa = placa[:-1] + str(rng.randint(0, 9))
        linha["placa"] = placa

    return estragar


def _quantidade(total_de_linhas: int, taxa: float) -> int:
    """Quantas linhas recebem um tipo de erro: a taxa, mas pelo menos 1."""
    if total_de_linhas == 0:
        return 0
    return max(1, round(total_de_linhas * taxa))


def _plantar_em_tabela(
    tabela: pd.DataFrame,
    nome_tabela: str,
    coluna_id: str,
    estragadores: dict[str, Estragador],
    com_duplicados: bool,
    rng: random.Random,
    taxa: float,
) -> tuple[pd.DataFrame, list[dict]]:
    """Planta os erros numa tabela. Cada linha recebe no máximo um erro."""
    linhas = tabela.to_dict("records")
    disponiveis = list(range(len(linhas)))
    rng.shuffle(disponiveis)
    gabarito = []

    for tipo_erro, estragar in estragadores.items():
        for _ in range(min(_quantidade(len(linhas), taxa), len(disponiveis))):
            posicao = disponiveis.pop()
            estragar(linhas[posicao], rng)
            gabarito.append(
                {"tabela": nome_tabela, "identificador": linhas[posicao][coluna_id], "tipo_erro": tipo_erro}
            )

    resultado = pd.DataFrame(linhas, columns=tabela.columns)

    if com_duplicados:
        a_duplicar = [
            disponiveis.pop()
            for _ in range(min(_quantidade(len(linhas), taxa), len(disponiveis)))
        ]
        for posicao in a_duplicar:
            gabarito.append(
                {"tabela": nome_tabela, "identificador": linhas[posicao][coluna_id], "tipo_erro": "duplicado"}
            )
        # A cópia fica logo abaixo da original, como numa exportação repetida.
        copias = resultado.iloc[a_duplicar]
        resultado = pd.concat([resultado, copias]).sort_index(kind="stable").reset_index(drop=True)

    return resultado, gabarito


def plantar_erros(
    arquivos: dict[str, pd.DataFrame],
    placas_da_frota: set[str],
    rng: random.Random,
    taxa: float = config.TAXA_DE_ERRO_POR_TIPO,
) -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    """Devolve cópias "sujas" dos arquivos e o gabarito com cada erro plantado."""
    viagens, erros_viagens = _plantar_em_tabela(
        arquivos["viagens"], "viagens", "id",
        {"chegada_antes_da_saida": _trocar_datas},
        com_duplicados=False, rng=rng, taxa=taxa,
    )
    abastecimentos, erros_abastecimentos = _plantar_em_tabela(
        arquivos["abastecimentos"], "abastecimentos", "id_transacao",
        {
            "placa_mal_formatada": _placa_mal_formatada,
            "litros_ausente": _apagar_litros,
            "odometro_digitado_errado": _odometro_com_digito_a_menos,
            "data_formato_diferente": _data_em_formato_iso,
        },
        com_duplicados=True, rng=rng, taxa=taxa,
    )
    manutencoes, erros_manutencoes = _plantar_em_tabela(
        arquivos["manutencoes"], "manutencoes", "os",
        {
            "placa_inexistente": _placa_inexistente(placas_da_frota),
            "valor_negativo": _valor_negativo,
        },
        com_duplicados=True, rng=rng, taxa=taxa,
    )

    sujos = {"viagens": viagens, "abastecimentos": abastecimentos, "manutencoes": manutencoes}
    gabarito = pd.DataFrame(
        erros_viagens + erros_abastecimentos + erros_manutencoes,
        columns=["tabela", "identificador", "tipo_erro"],
    )
    return sujos, gabarito

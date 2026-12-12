"""Avalia o pipeline contra o gabarito do simulador.

Critério de aceite 5 (docs/definicao-do-problema.md): o pipeline detecta
pelo menos 90% dos erros plantados.

Uso, a partir da raiz do projeto (depois de rodar o pipeline):

    python -m frota.pipeline.avaliar
"""

import sys
from pathlib import Path

import pandas as pd

ARQUIVO_PROBLEMAS = Path("data") / "staging" / "problemas_encontrados.csv"
ARQUIVO_GABARITO = Path("data") / "gabarito" / "erros_plantados.csv"
ARQUIVO_ABASTECIMENTOS = Path("data") / "staging" / "abastecimentos.csv"
ARQUIVO_VERDADE_ABASTECIMENTOS = Path("data") / "gabarito" / "verdade_abastecimentos.csv"

META_DE_DETECCAO = 0.90
CHAVE = ["tabela", "identificador", "tipo"]


def _chaves(tabela: pd.DataFrame, coluna_tipo: str) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "tabela": tabela["tabela"].astype(str),
            "identificador": tabela["identificador"].astype(str),
            "tipo": tabela[coluna_tipo].astype(str),
        }
    ).drop_duplicates()


def avaliar_deteccao(problemas: pd.DataFrame, gabarito: pd.DataFrame) -> pd.DataFrame:
    """Quantos erros plantados de cada tipo o pipeline encontrou."""
    plantados = _chaves(gabarito, "tipo_erro")
    encontrados = _chaves(problemas, "tipo").assign(detectado=True)
    cruzado = plantados.merge(encontrados, on=CHAVE, how="left")
    cruzado["detectado"] = cruzado["detectado"].fillna(False).astype(bool)

    por_tipo = cruzado.groupby("tipo").agg(
        plantados=("detectado", "size"), detectados=("detectado", "sum")
    )
    por_tipo.loc["TOTAL"] = por_tipo.sum()
    por_tipo["taxa"] = (por_tipo["detectados"] / por_tipo["plantados"]).round(3)
    return por_tipo


def falsos_alarmes(problemas: pd.DataFrame, gabarito: pd.DataFrame) -> pd.DataFrame:
    """Problemas apontados pelo pipeline que não foram plantados."""
    plantados = _chaves(gabarito, "tipo_erro").assign(plantado=True)
    encontrados = _chaves(problemas, "tipo")
    cruzado = encontrados.merge(plantados, on=CHAVE, how="left")
    return cruzado[cruzado["plantado"].isna()].drop(columns="plantado")


def conferir_ligacao_com_viagens(
    abastecimentos: pd.DataFrame, verdade: pd.DataFrame
) -> float:
    """Fração dos abastecimentos ligados à viagem certa.

    No simulador, id_transacao = 100.000 + id interno do abastecimento.
    """
    certo = verdade.assign(id=verdade["id"] + 100_000)[["id", "viagem_id"]]
    comparado = abastecimentos[["id", "viagem_id"]].merge(certo, on="id", suffixes=("", "_certo"))
    return float((comparado["viagem_id"] == comparado["viagem_id_certo"]).mean())


def main() -> int:
    problemas = pd.read_csv(ARQUIVO_PROBLEMAS, dtype=str)
    gabarito = pd.read_csv(ARQUIVO_GABARITO, dtype=str)

    deteccao = avaliar_deteccao(problemas, gabarito)
    print("Detecção dos erros plantados:\n")
    print(deteccao.to_string())

    alarmes = falsos_alarmes(problemas, gabarito)
    print(f"\nFalsos alarmes: {len(alarmes)}")
    if len(alarmes):
        print(alarmes.to_string(index=False))

    ligacao = conferir_ligacao_com_viagens(
        pd.read_csv(ARQUIVO_ABASTECIMENTOS), pd.read_csv(ARQUIVO_VERDADE_ABASTECIMENTOS)
    )
    print(f"\nAbastecimentos ligados à viagem certa: {ligacao:.1%}")

    taxa = deteccao.loc["TOTAL", "taxa"]
    aprovado = taxa >= META_DE_DETECCAO
    print(f"\nCritério de aceite 5 (≥ {META_DE_DETECCAO:.0%}): {taxa:.1%} → "
          f"{'APROVADO' if aprovado else 'REPROVADO'}")
    return 0 if aprovado else 1


if __name__ == "__main__":
    sys.exit(main())

"""Orquestra o pipeline: lê os arquivos brutos, trata e grava a camada staging.

Uso, a partir da raiz do projeto (depois de rodar o simulador):

    python -m frota.pipeline.processar

O pipeline NUNCA lê a pasta data/gabarito. Quem compara o resultado com o
gabarito é o avaliador (frota/pipeline/avaliar.py).
"""

import shutil
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd

from frota.pipeline.transformar import (
    tratar_abastecimentos,
    tratar_manutencoes,
    tratar_viagens,
)

PASTA_BRUTA = Path("data") / "raw"
PASTA_STAGING = Path("data") / "staging"

CADASTROS = ["rotas", "caminhoes", "motoristas", "clientes"]

# Como ler cada arquivo de origem (ver docs/simulador.md).
# dtype=str e keep_default_na=False: tudo chega como texto, e campo vazio
# continua sendo "" (e não vira NaN), para as regras decidirem o que fazer.
FORMATO_DE_LEITURA = {
    "viagens": {"sep": ",", "encoding": "utf-8"},
    "abastecimentos": {"sep": ";", "encoding": "latin-1"},
    "manutencoes": {"sep": ";", "encoding": "utf-8"},
}


@dataclass
class ResultadoPipeline:
    tabelas: dict[str, pd.DataFrame]
    quarentena: dict[str, pd.DataFrame]
    problemas: pd.DataFrame


def ler_arquivos_brutos(pasta: Path = PASTA_BRUTA) -> dict[str, pd.DataFrame]:
    """Lê os três arquivos da operação como texto puro."""
    return {
        nome: pd.read_csv(pasta / f"{nome}.csv", dtype=str, keep_default_na=False, **formato)
        for nome, formato in FORMATO_DE_LEITURA.items()
    }


def processar(brutos: dict[str, pd.DataFrame], caminhoes: pd.DataFrame) -> ResultadoPipeline:
    """Trata os três arquivos. A ordem importa: os abastecimentos são ligados
    às viagens, então as viagens precisam estar limpas primeiro."""
    placa_para_id = dict(zip(caminhoes["placa"], caminhoes["id"].astype(int)))

    viagens = tratar_viagens(brutos["viagens"])
    abastecimentos = tratar_abastecimentos(brutos["abastecimentos"], placa_para_id, viagens.limpa)
    manutencoes = tratar_manutencoes(brutos["manutencoes"], placa_para_id)

    resultados = {"viagens": viagens, "abastecimentos": abastecimentos, "manutencoes": manutencoes}
    problemas = [problema for r in resultados.values() for problema in r.problemas]
    return ResultadoPipeline(
        tabelas={nome: r.limpa for nome, r in resultados.items()},
        quarentena={nome: r.quarentena for nome, r in resultados.items()},
        problemas=pd.DataFrame(
            [asdict(p) for p in problemas],
            columns=["tabela", "identificador", "tipo", "acao", "detalhe"],
        ),
    )


def salvar(
    resultado: ResultadoPipeline, pasta_bruta: Path = PASTA_BRUTA, pasta: Path = PASTA_STAGING
) -> None:
    """Grava a camada staging: tabelas limpas, quarentena e relatório de problemas."""
    pasta.mkdir(parents=True, exist_ok=True)
    # Os cadastros já chegam limpos: só são copiados para a staging.
    for nome in CADASTROS:
        shutil.copyfile(pasta_bruta / f"{nome}.csv", pasta / f"{nome}.csv")
    for nome, tabela in resultado.tabelas.items():
        tabela.to_csv(pasta / f"{nome}.csv", index=False, encoding="utf-8")
    for nome, tabela in resultado.quarentena.items():
        tabela.to_csv(pasta / f"quarentena_{nome}.csv", index=False, encoding="utf-8")
    resultado.problemas.to_csv(pasta / "problemas_encontrados.csv", index=False, encoding="utf-8")


def main() -> None:
    caminhoes = pd.read_csv(PASTA_BRUTA / "caminhoes.csv")
    resultado = processar(ler_arquivos_brutos(), caminhoes)
    salvar(resultado)

    print(f"Staging gravada em {PASTA_STAGING.as_posix()}/:")
    for nome, tabela in resultado.tabelas.items():
        print(f"  {nome}: {len(tabela)} linhas limpas, {len(resultado.quarentena[nome])} em quarentena")
    resumo = resultado.problemas.groupby(["tipo", "acao"]).size()
    print(f"\n{len(resultado.problemas)} problemas encontrados:")
    for (tipo, acao), quantidade in resumo.items():
        print(f"  {tipo:<28} {acao:<14} {quantidade}")


if __name__ == "__main__":
    main()

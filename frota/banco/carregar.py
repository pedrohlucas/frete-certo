"""Carga dos dados no PostgreSQL (camadas raw e staging).

Uso, a partir da raiz do projeto (depois de rodar o pipeline):

    python -m frota.banco.carregar

A carga é COMPLETA e IDEMPOTENTE: cada execução apaga e recarrega tudo,
então rodar duas vezes dá o mesmo resultado que rodar uma. E é feita numa
única TRANSAÇÃO: se qualquer passo falhar, nada muda no banco.
"""

import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import Connection, Text, text

from frota.banco.conexao import ConfiguracaoAusente, criar_engine, garantir_banco, nome_do_banco
from frota.pipeline.processar import CADASTROS, PASTA_BRUTA, PASTA_STAGING, ler_arquivos_brutos

ARQUIVO_ESTRUTURA = Path("sql") / "01_estrutura.sql"
ARQUIVO_ANALYTICS = Path("sql") / "02_analytics.sql"

# Tabelas tipadas da staging, NA ORDEM DE CARGA: quem é referenciado por
# chave estrangeira vem antes de quem referencia (caminhões antes de viagens,
# viagens antes de abastecimentos).
TABELAS_STAGING = {
    "rotas": {},
    "caminhoes": {},
    "motoristas": {"datas": ["data_admissao"]},
    "clientes": {},
    "viagens": {"datas_horas": ["data_saida", "data_chegada"]},
    "abastecimentos": {"datas_horas": ["data"], "inteiros_opcionais": ["odometro_km"]},
    "manutencoes": {"datas": ["data"]},
    "preco_diesel_anp": {"datas": ["semana_inicio"]},
}

# Relatórios do pipeline: vão para a staging como texto, só para consulta.
RELATORIOS = ["problemas_encontrados", "quarentena_viagens", "quarentena_abastecimentos", "quarentena_manutencoes"]


def ler_tabela_staging(nome: str, pasta: Path = PASTA_STAGING) -> pd.DataFrame:
    """Lê um CSV da staging convertendo as colunas de data."""
    tipos = TABELAS_STAGING[nome]
    tabela = pd.read_csv(pasta / f"{nome}.csv")
    for coluna in tipos.get("datas_horas", []):
        tabela[coluna] = pd.to_datetime(tabela[coluna])
    for coluna in tipos.get("datas", []):
        tabela[coluna] = pd.to_datetime(tabela[coluna]).dt.date
    for coluna in tipos.get("inteiros_opcionais", []):
        tabela[coluna] = tabela[coluna].astype("Int64")
    return tabela


def comandos_do_script(script: str) -> list[str]:
    """Separa um script SQL em comandos.

    O pg8000 executa um comando por vez, então o script é dividido no ";".
    Linhas de comentário (--) são descartadas antes, porque podem conter ";".
    Simples de propósito: os scripts do projeto não têm ";" dentro de textos.
    """
    sem_comentarios = "\n".join(
        linha for linha in script.splitlines() if not linha.strip().startswith("--")
    )
    return [comando.strip() for comando in sem_comentarios.split(";") if comando.strip()]


def _executar_script(conexao: Connection, arquivo: Path) -> None:
    for comando in comandos_do_script(arquivo.read_text(encoding="utf-8")):
        conexao.exec_driver_sql(comando)


def _como_texto(conexao: Connection, tabela: pd.DataFrame, schema: str, nome: str) -> int:
    """Grava uma tabela com todas as colunas como texto (recriando a tabela)."""
    tabela.to_sql(
        nome, conexao, schema=schema, if_exists="replace", index=False,
        dtype={coluna: Text() for coluna in tabela.columns},
    )
    return len(tabela)


def carregar(conexao: Connection) -> dict[str, int]:
    """Cria a estrutura, carrega as camadas raw e staging e cria as visões da analytics.

    Returns:
        Quantidade de linhas carregadas por tabela ("schema.tabela").
    """
    contagem = {}

    _executar_script(conexao, ARQUIVO_ESTRUTURA)

    # raw: exatamente como chegou dos sistemas de origem.
    brutos = ler_arquivos_brutos()
    for nome in CADASTROS:
        brutos[nome] = pd.read_csv(PASTA_BRUTA / f"{nome}.csv", dtype=str, keep_default_na=False)
    for nome, tabela in brutos.items():
        contagem[f"raw.{nome}"] = _como_texto(conexao, tabela, "raw", nome)

    # staging: tabelas tipadas, criadas pelo 01_estrutura.sql.
    for nome in TABELAS_STAGING:
        tabela = ler_tabela_staging(nome)
        tabela.to_sql(nome, conexao, schema="staging", if_exists="append", index=False)
        contagem[f"staging.{nome}"] = len(tabela)

    for nome in RELATORIOS:
        tabela = pd.read_csv(PASTA_STAGING / f"{nome}.csv", dtype=str, keep_default_na=False)
        contagem[f"staging.{nome}"] = _como_texto(conexao, tabela, "staging", nome)

    # analytics: as visões dependem das tabelas da staging, que acabaram de
    # ser recriadas (o DROP ... CASCADE do 01_estrutura.sql apaga as visões).
    _executar_script(conexao, ARQUIVO_ANALYTICS)

    return contagem


def conferir(conexao: Connection) -> dict[str, int]:
    """Algumas conferências depois da carga, feitas pelo próprio banco."""
    consultas = {
        "viagens sem abastecimento": """
            SELECT count(*) FROM staging.viagens v
            LEFT JOIN staging.abastecimentos a ON a.viagem_id = v.id
            WHERE a.id IS NULL""",
        "viagens com prejuízo": "SELECT count(*) FROM analytics.margem_por_viagem WHERE margem < 0",
        "linhas brutas descartadas (duplicadas ou em quarentena)": """
            SELECT (SELECT count(*) FROM raw.abastecimentos) + (SELECT count(*) FROM raw.manutencoes)
                 - (SELECT count(*) FROM staging.abastecimentos) - (SELECT count(*) FROM staging.manutencoes)""",
    }
    return {descricao: conexao.execute(text(sql)).scalar() for descricao, sql in consultas.items()}


def main() -> int:
    try:
        criado = garantir_banco()
    except ConfiguracaoAusente as erro:
        print(erro)
        return 1

    nome = nome_do_banco()
    print(f"Banco {nome} {'criado' if criado else 'já existia'}.")

    engine = criar_engine()
    with engine.begin() as conexao:  # uma transação só: ou carrega tudo, ou nada
        contagem = carregar(conexao)
        conferencias = conferir(conexao)
    engine.dispose()

    print("\nLinhas carregadas:")
    for tabela, linhas in contagem.items():
        print(f"  {tabela:<40} {linhas:>5}")
    print("\nConferências:")
    for descricao, valor in conferencias.items():
        print(f"  {descricao}: {valor}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

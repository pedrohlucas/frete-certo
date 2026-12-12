"""Conexão com o PostgreSQL.

As credenciais vêm do arquivo .env (veja .env.example), que fica fora do Git.
Nenhuma senha é escrita no código.
"""

import os

from dotenv import load_dotenv
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL


class ConfiguracaoAusente(RuntimeError):
    """O .env não existe ou está incompleto."""


def _url(banco: str | None = None) -> URL:
    load_dotenv()
    senha = os.getenv("PGPASSWORD")
    if not senha or senha == "coloque_a_sua_senha_aqui":
        raise ConfiguracaoAusente(
            "Senha do banco não configurada. Copie .env.example para .env "
            "e preencha PGPASSWORD."
        )
    # URL.create monta o endereço com segurança, mesmo se a senha tiver @, : ou /.
    return URL.create(
        "postgresql+pg8000",  # driver 100% Python (sem DLL, ver docs/banco.md)
        username=os.getenv("PGUSER", "postgres"),
        password=senha,
        host=os.getenv("PGHOST", "localhost"),
        port=int(os.getenv("PGPORT", "5432")),
        database=banco or os.getenv("PGDATABASE", "frete_certo"),
    )


def nome_do_banco() -> str:
    load_dotenv()
    return os.getenv("PGDATABASE", "frete_certo")


def criar_engine() -> Engine:
    """Engine conectada ao banco do projeto."""
    return create_engine(_url())


def garantir_banco() -> bool:
    """Cria o banco do projeto, se ainda não existir.

    CREATE DATABASE não pode rodar dentro de uma transação, por isso a
    conexão usa AUTOCOMMIT e se conecta ao banco padrão "postgres".

    Returns:
        True se o banco foi criado agora, False se já existia.
    """
    nome = nome_do_banco()
    engine = create_engine(_url("postgres"), isolation_level="AUTOCOMMIT")
    with engine.connect() as conexao:
        existe = conexao.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :nome"), {"nome": nome}
        ).scalar()
        if not existe:
            conexao.exec_driver_sql(f'CREATE DATABASE "{nome}"')
    engine.dispose()
    return not existe

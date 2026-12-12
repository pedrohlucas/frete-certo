"""Fixtures compartilhadas entre os arquivos de teste."""

import pytest
from sqlalchemy import text

from frota.banco.conexao import ConfiguracaoAusente, criar_engine, garantir_banco
from frota.pipeline.processar import PASTA_STAGING


@pytest.fixture(scope="module")
def conexao():
    if not (PASTA_STAGING / "viagens.csv").exists():
        pytest.skip("rode o simulador e o pipeline antes")
    try:
        garantir_banco()
        engine = criar_engine()
        with engine.connect() as teste:
            teste.execute(text("SELECT 1"))
    except ConfiguracaoAusente:
        pytest.skip(".env não configurado")
    except Exception as erro:  # banco desligado, senha errada...
        pytest.skip(f"banco indisponível: {erro}")

    from frota.banco.carregar import carregar

    with engine.connect() as con:
        transacao = con.begin()
        carregar(con)
        yield con
        transacao.rollback()  # o teste não deixa rastro no banco
    engine.dispose()

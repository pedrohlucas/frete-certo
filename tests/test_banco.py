"""Testes da carga no PostgreSQL.

Os testes de integração rodam contra o banco de verdade e são PULADOS
automaticamente se o .env não estiver configurado ou o banco estiver
desligado (por exemplo, num computador sem PostgreSQL).
Eles também precisam que o simulador e o pipeline já tenham rodado.
"""

from pathlib import Path

import pytest
from sqlalchemy import text

from frota.banco.carregar import ARQUIVO_ESTRUTURA, TABELAS_STAGING, comandos_do_script, ler_tabela_staging
from frota.banco.conexao import ConfiguracaoAusente, criar_engine, garantir_banco
from frota.pipeline.processar import PASTA_STAGING


def test_script_e_dividido_em_comandos():
    script = """
    -- comentário com ; no meio
    CREATE SCHEMA a;
    CREATE TABLE a.t (
        id integer  -- comentário no fim da linha
    );
    """
    comandos = comandos_do_script(script)
    assert len(comandos) == 2
    assert comandos[0] == "CREATE SCHEMA a"


def test_estrutura_cria_todas_as_tabelas_da_staging():
    comandos = comandos_do_script(ARQUIVO_ESTRUTURA.read_text(encoding="utf-8"))
    criadas = [c.split()[2].removeprefix("staging.") for c in comandos if c.startswith("CREATE TABLE")]
    assert sorted(criadas) == sorted(TABELAS_STAGING)


# --- Integração (precisa do banco) -----------------------------------------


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


def _contar(conexao, tabela: str) -> int:
    return conexao.execute(text(f"SELECT count(*) FROM {tabela}")).scalar()


def test_cada_tabela_tem_as_linhas_do_csv(conexao):
    for nome in TABELAS_STAGING:
        assert _contar(conexao, f"staging.{nome}") == len(ler_tabela_staging(nome)), nome


def test_raw_guarda_as_linhas_com_erro(conexao):
    # Os duplicados estão no raw, mas não na staging.
    assert _contar(conexao, "raw.abastecimentos") > _contar(conexao, "staging.abastecimentos")


def test_todo_abastecimento_tem_viagem(conexao):
    sem_viagem = conexao.execute(text("""
        SELECT count(*) FROM staging.abastecimentos a
        LEFT JOIN staging.viagens v ON v.id = a.viagem_id
        WHERE v.id IS NULL
    """)).scalar()
    assert sem_viagem == 0


def test_banco_recusa_viagem_com_chegada_antes_da_saida(conexao):
    salvamento = conexao.begin_nested()
    with pytest.raises(Exception, match="check"):
        conexao.execute(text("""
            INSERT INTO staging.viagens VALUES
            (99999, 1, 1, 1, 1, '2026-01-05 18:00', '2026-01-05 08:00',
             'concluida', 6, 250, 350, 1150)
        """))
    salvamento.rollback()

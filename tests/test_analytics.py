"""Testes da camada analytics (precisam do banco; fixture em conftest.py).

O teste mais importante confere que o SQL segue as MESMAS regras de negócio
do Python (frota/negocio/): se alguém mudar uma fórmula de um lado só, ele falha.
"""

from collections import defaultdict

import pandas as pd
import pytest
from sqlalchemy import text

from frota.banco.carregar import ler_tabela_staging
from frota.negocio.frete import calcular_km_rodados
from frota.negocio.margem import calcular_margem, calcular_margem_percentual
from frota.negocio.rateio import ratear_manutencao_por_km
from frota.simulador import config


def _consultar(conexao, sql: str) -> pd.DataFrame:
    resultado = conexao.execute(text(sql))
    return pd.DataFrame(resultado.fetchall(), columns=list(resultado.keys()))


def _margens_calculadas_em_python() -> dict[int, tuple[float, float]]:
    """Margem e margem % de cada viagem, usando só as funções de frota/negocio."""
    viagens = ler_tabela_staging("viagens")
    rotas = ler_tabela_staging("rotas").set_index("id")
    diesel = ler_tabela_staging("abastecimentos").set_index("viagem_id")["valor_total"]
    manutencoes = ler_tabela_staging("manutencoes")

    viagens["km"] = [calcular_km_rodados(rotas.loc[r, "distancia_ida_km"]) for r in viagens["rota_id"]]
    viagens["mes"] = viagens["data_saida"].dt.to_period("M")
    km_no_mes = viagens.groupby(["caminhao_id", "mes"])["km"].sum()

    custo_no_mes = defaultdict(float)
    for m in manutencoes.itertuples():
        custo_no_mes[(m.caminhao_id, pd.Period(m.data, "M"))] += m.valor

    margens = {}
    for v in viagens.itertuples():
        manutencao = round(
            ratear_manutencao_por_km(custo_no_mes[(v.caminhao_id, v.mes)], km_no_mes[(v.caminhao_id, v.mes)], v.km), 2
        )
        margem = calcular_margem(v.frete_cobrado, diesel[v.id], v.pedagio, v.valor_motorista, manutencao)
        margens[v.id] = (margem, calcular_margem_percentual(margem, v.frete_cobrado))
    return margens


def test_sql_e_python_calculam_a_mesma_margem(conexao):
    sql = _consultar(conexao, "SELECT viagem_id, margem, margem_percentual FROM analytics.margem_por_viagem")
    python = _margens_calculadas_em_python()
    assert len(sql) == len(python)
    for linha in sql.itertuples():
        margem, percentual = python[linha.viagem_id]
        assert float(linha.margem) == pytest.approx(margem, abs=0.01)
        assert float(linha.margem_percentual) == pytest.approx(percentual, abs=0.05)


def test_rateio_distribui_toda_a_manutencao(conexao):
    rateado = conexao.execute(text("SELECT sum(manutencao) FROM analytics.margem_por_viagem")).scalar()
    total = conexao.execute(text("SELECT sum(valor) FROM staging.manutencoes")).scalar()
    # Diferença só de arredondamento (centavos por viagem).
    assert float(rateado) == pytest.approx(float(total), abs=2.0)


def test_resumos_batem_com_o_total(conexao):
    total = conexao.execute(text("SELECT sum(margem) FROM analytics.margem_por_viagem")).scalar()
    for visao in ["margem_por_cliente", "margem_por_rota", "resumo_mensal"]:
        assert conexao.execute(text(f"SELECT sum(margem) FROM analytics.{visao}")).scalar() == total, visao


# --- As anomalias plantadas pelo simulador precisam aparecer ---------------


def test_caminhao_com_defeito_tem_o_pior_desvio_de_consumo(conexao):
    pior = conexao.execute(text("""
        SELECT caminhao_id FROM analytics.consumo_por_caminhao
        ORDER BY desvio_da_referencia_percentual LIMIT 1
    """)).scalar()
    assert pior == config.CAMINHAO_COM_DEFEITO


def test_consumo_do_caminhao_com_defeito_piora_toda_semana(conexao):
    semanas = _consultar(conexao, f"""
        SELECT km_por_litro FROM analytics.consumo_semanal_por_caminhao
        WHERE caminhao_id = {config.CAMINHAO_COM_DEFEITO} ORDER BY semana_inicio
    """)["km_por_litro"].astype(float)
    assert semanas.is_monotonic_decreasing


def test_so_o_motorista_fraudador_tem_viagens_suspeitas(conexao):
    suspeitos = _consultar(conexao, """
        SELECT motorista_id FROM analytics.consumo_por_motorista WHERE viagens_suspeitas > 0
    """)["motorista_id"].tolist()
    assert suspeitos == [config.MOTORISTA_FRAUDADOR]

"""Testes das regras de rateio."""

import pytest

from frota.negocio.rateio import ratear_manutencao_por_km


def test_rateio_manutencao_proporcional_aos_km():
    # R$ 3.000 em 6.000 km = R$ 0,50/km; viagem de 340 km = R$ 170
    custo = ratear_manutencao_por_km(
        custo_manutencao_mes=3000, km_rodados_mes=6000, km_rodados_viagem=340
    )
    assert custo == pytest.approx(170)


def test_rateio_soma_das_viagens_fecha_com_o_total_do_mes():
    # Três viagens que somam os 6.000 km do mês precisam somar os R$ 3.000.
    viagens_km = [340, 2660, 3000]
    total = sum(
        ratear_manutencao_por_km(3000, 6000, km_viagem) for km_viagem in viagens_km
    )
    assert total == pytest.approx(3000)


def test_rateio_sem_km_no_mes_gera_erro():
    with pytest.raises(ValueError):
        ratear_manutencao_por_km(
            custo_manutencao_mes=3000, km_rodados_mes=0, km_rodados_viagem=340
        )

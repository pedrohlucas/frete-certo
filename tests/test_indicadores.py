"""Testes dos indicadores de desempenho dos caminhões."""

import pytest

from frota.negocio.indicadores import (
    calcular_consumo_km_por_litro,
    calcular_custo_por_km,
)


def test_custo_por_km():
    # R$ 1.888 de custo em 340 km rodados
    assert calcular_custo_por_km(custo_total=1888, km_rodados=340) == pytest.approx(
        5.55, abs=0.01
    )


def test_custo_por_km_sem_km_rodados_gera_erro():
    with pytest.raises(ValueError):
        calcular_custo_por_km(custo_total=1000, km_rodados=0)


def test_consumo_km_por_litro():
    # 340 km com 136 litros = 2,5 km/l
    assert calcular_consumo_km_por_litro(km_rodados=340, litros=136) == pytest.approx(2.5)


def test_consumo_sem_litros_gera_erro():
    with pytest.raises(ValueError):
        calcular_consumo_km_por_litro(km_rodados=340, litros=0)

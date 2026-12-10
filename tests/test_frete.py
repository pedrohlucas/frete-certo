"""Testes das regras de frete (carga fechada)."""

import pytest

from frota.negocio.frete import calcular_frete, calcular_km_rodados


def test_km_rodados_inclui_a_volta_vazia():
    assert calcular_km_rodados(170) == 340


def test_km_rodados_com_distancia_zero_gera_erro():
    with pytest.raises(ValueError):
        calcular_km_rodados(0)


def test_frete_exemplo_santos_campinas():
    # 170 km de ida, R$ 6,50/km, R$ 300 de pedágio:
    # 6,50 × 340 km + 300 = R$ 2.510
    frete = calcular_frete(distancia_ida_km=170, tarifa_por_km=6.5, pedagio=300)
    assert frete == pytest.approx(2510)

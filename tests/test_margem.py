"""Testes das regras de margem."""

import pytest

from frota.negocio.margem import calcular_margem, calcular_margem_percentual


def test_margem_positiva_exemplo_santos_campinas():
    # Exemplo da definição do problema: frete de R$ 2.510 e custos de R$ 1.888.
    margem = calcular_margem(
        frete=2510, diesel=816, pedagio=300, motorista=500, manutencao=272
    )
    assert margem == pytest.approx(622)


def test_margem_negativa_indica_prejuizo():
    # A antiga regra de frete por item dava R$ 900 para os mesmos custos.
    margem = calcular_margem(
        frete=900, diesel=816, pedagio=300, motorista=500, manutencao=272
    )
    assert margem == pytest.approx(-988)


def test_margem_percentual():
    assert calcular_margem_percentual(margem=622, frete=2510) == pytest.approx(
        24.78, abs=0.01
    )


def test_margem_percentual_com_frete_zero_gera_erro():
    with pytest.raises(ValueError):
        calcular_margem_percentual(margem=100, frete=0)

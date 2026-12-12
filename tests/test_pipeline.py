"""Testes do pipeline de validação e transformação."""

import random
from dataclasses import asdict
from datetime import date, datetime, timedelta

import pandas as pd
import pytest

from frota.pipeline.avaliar import (
    avaliar_deteccao,
    conferir_ligacao_com_viagens,
    falsos_alarmes,
)
from frota.pipeline.processar import processar
from frota.pipeline.transformar import (
    converter_data_hora,
    converter_moeda_br,
    converter_numero_br,
    normalizar_placa,
    padronizar_tipo_manutencao,
    tratar_abastecimentos,
    tratar_manutencoes,
    tratar_viagens,
)
from frota.simulador.cadastros import gerar_cadastros
from frota.simulador.erros import plantar_erros
from frota.simulador.exportar import montar_arquivos_de_origem
from frota.simulador.operacao import simular_operacao

PLACAS = {"ABC1D23": 1, "XYZ9K88": 2}

# --- Conversões ------------------------------------------------------------


def test_normalizar_placa():
    assert normalizar_placa("abc-1d23") == "ABC1D23"
    assert normalizar_placa(" ABC1D23 ") == "ABC1D23"


def test_converter_numero_br():
    assert converter_numero_br("1.234,56") == pytest.approx(1234.56)
    assert converter_numero_br("6,4") == pytest.approx(6.4)
    assert converter_numero_br("") is None


def test_converter_moeda_br():
    assert converter_moeda_br("R$ 3.200,50") == pytest.approx(3200.50)
    assert converter_moeda_br("-R$ 10,00") == pytest.approx(-10.0)


def test_converter_data_hora_nos_dois_formatos():
    assert converter_data_hora("05/01/2026 18:32") == (datetime(2026, 1, 5, 18, 32), False)
    assert converter_data_hora("2026-01-05 18:32") == (datetime(2026, 1, 5, 18, 32), True)
    assert converter_data_hora("ontem") == (None, False)


def test_padronizar_tipo_manutencao():
    for texto in ["PREVENTIVA", "Prev.", "preventiva "]:
        assert padronizar_tipo_manutencao(texto) == "preventiva"
    assert padronizar_tipo_manutencao("Corr.") == "corretiva"
    assert padronizar_tipo_manutencao("lavagem") is None


# --- Regras de cada tabela -------------------------------------------------


def _viagem(id_, saida, chegada, caminhao="1"):
    return {
        "id": id_, "caminhao_id": caminhao, "motorista_id": "1", "cliente_id": "1",
        "rota_id": "1", "data_saida": saida, "data_chegada": chegada, "status": "concluida",
        "tarifa_por_km": "6.0", "pedagio": "250", "valor_motorista": "350", "frete_cobrado": "1150.0",
    }


def test_viagem_com_datas_trocadas_e_destrocada():
    bruto = pd.DataFrame([_viagem("1", "2026-01-05 18:00:00", "2026-01-05 08:00:00")])
    resultado = tratar_viagens(bruto)
    viagem = resultado.limpa.iloc[0]
    assert viagem["data_saida"] < viagem["data_chegada"]
    assert resultado.problemas[0].tipo == "chegada_antes_da_saida"


def _abastecimento(id_, data_hora, placa="ABC1D23", litros="100,00", odometro="500000"):
    return {
        "id_transacao": id_, "data_hora": data_hora, "placa": placa, "posto": "POSTO",
        "municipio": "SANTOS", "litros": litros, "preco_litro": "6,50",
        "valor_total": "650,00", "odometro": odometro,
    }


@pytest.fixture
def viagens_limpas():
    bruto = pd.DataFrame(
        [
            _viagem("1", "2026-01-05 08:00:00", "2026-01-05 18:00:00"),
            _viagem("2", "2026-01-06 08:00:00", "2026-01-06 18:00:00"),
            _viagem("3", "2026-01-07 08:00:00", "2026-01-07 18:00:00"),
        ]
    )
    return tratar_viagens(bruto).limpa


def test_abastecimento_e_ligado_a_viagem_que_acabou_de_chegar(viagens_limpas):
    bruto = pd.DataFrame([_abastecimento("1", "06/01/2026 18:20")])
    resultado = tratar_abastecimentos(bruto, PLACAS, viagens_limpas)
    assert resultado.limpa.iloc[0]["viagem_id"] == 2


def test_abastecimento_longe_de_qualquer_chegada_vai_para_quarentena(viagens_limpas):
    bruto = pd.DataFrame([_abastecimento("1", "06/01/2026 03:00")])
    resultado = tratar_abastecimentos(bruto, PLACAS, viagens_limpas)
    assert resultado.limpa.empty
    assert resultado.quarentena.iloc[0]["motivo"] == "abastecimento_sem_viagem"


def test_litros_ausente_e_recalculado(viagens_limpas):
    bruto = pd.DataFrame([_abastecimento("1", "05/01/2026 18:20", litros="")])
    resultado = tratar_abastecimentos(bruto, PLACAS, viagens_limpas)
    assert resultado.limpa.iloc[0]["litros"] == pytest.approx(100.0)  # 650 ÷ 6,50


def test_duplicado_e_removido(viagens_limpas):
    linha = _abastecimento("1", "05/01/2026 18:20")
    resultado = tratar_abastecimentos(pd.DataFrame([linha, linha]), PLACAS, viagens_limpas)
    assert len(resultado.limpa) == 1
    assert [p.tipo for p in resultado.problemas] == ["duplicado"]


def test_odometro_com_digito_a_menos_e_apagado(viagens_limpas):
    bruto = pd.DataFrame(
        [
            _abastecimento("1", "05/01/2026 18:20", odometro="500000"),
            _abastecimento("2", "06/01/2026 18:20", odometro="50034"),
            _abastecimento("3", "07/01/2026 18:20", odometro="500680"),
        ]
    )
    resultado = tratar_abastecimentos(bruto, PLACAS, viagens_limpas)
    odometros = resultado.limpa.set_index("id")["odometro_km"]
    assert pd.isna(odometros[2])
    assert odometros[1] == 500000
    # A linha continua: o custo do diesel não pode sumir.
    assert len(resultado.limpa) == 3


def _manutencao(os_, placa="ABC1D23", valor="R$ 3.000,00", tipo="Prev."):
    return {
        "os": os_, "data": "05/01/2026", "placa": placa, "tipo": tipo,
        "servico": "Revisão", "valor": valor, "km": "500000",
    }


def test_manutencao_com_valor_negativo_vai_para_quarentena():
    bruto = pd.DataFrame([_manutencao("1", valor="-R$ 3.000,00")])
    resultado = tratar_manutencoes(bruto, PLACAS)
    assert resultado.limpa.empty
    assert resultado.quarentena.iloc[0]["motivo"] == "valor_negativo"


def test_manutencao_de_placa_inexistente_vai_para_quarentena():
    bruto = pd.DataFrame([_manutencao("1", placa="AAA0A00")])
    resultado = tratar_manutencoes(bruto, PLACAS)
    assert resultado.quarentena.iloc[0]["motivo"] == "placa_inexistente"


def test_manutencao_valida_e_convertida():
    resultado = tratar_manutencoes(pd.DataFrame([_manutencao("1")]), PLACAS)
    manutencao = resultado.limpa.iloc[0]
    assert manutencao["tipo"] == "preventiva"
    assert manutencao["valor"] == pytest.approx(3000.0)
    assert manutencao["data"] == date(2026, 1, 5)


# --- Teste de ponta a ponta: critério de aceite 5 --------------------------


@pytest.fixture(scope="module")
def simulacao_com_erros():
    """Simula 4 semanas, planta os erros e roda o pipeline, tudo em memória."""
    precos = {
        (date(2026, 1, 5) + timedelta(weeks=semana), "SANTOS"): 6.40 for semana in range(4)
    }
    cadastros = gerar_cadastros()
    operacao = simular_operacao(cadastros, precos)
    arquivos = montar_arquivos_de_origem(operacao, cadastros, random.Random(1))
    caminhoes = pd.DataFrame([asdict(c) for c in cadastros.caminhoes])
    sujos, gabarito = plantar_erros(arquivos, set(caminhoes["placa"]), random.Random(2))
    return operacao, gabarito, processar(sujos, caminhoes)


def test_pipeline_detecta_pelo_menos_90_por_cento_dos_erros(simulacao_com_erros):
    _, gabarito, resultado = simulacao_com_erros
    deteccao = avaliar_deteccao(resultado.problemas, gabarito)
    assert deteccao.loc["TOTAL", "taxa"] >= 0.90


def test_pipeline_nao_da_falso_alarme(simulacao_com_erros):
    _, gabarito, resultado = simulacao_com_erros
    assert falsos_alarmes(resultado.problemas, gabarito).empty


def test_todos_os_abastecimentos_ligados_a_viagem_certa(simulacao_com_erros):
    operacao, _, resultado = simulacao_com_erros
    verdade = pd.DataFrame([asdict(a) for a in operacao.abastecimentos])
    assert conferir_ligacao_com_viagens(resultado.tabelas["abastecimentos"], verdade) == 1.0


def test_litros_recalculados_batem_com_a_verdade(simulacao_com_erros):
    operacao, _, resultado = simulacao_com_erros
    verdade = {100_000 + a.id: a.litros for a in operacao.abastecimentos}
    for linha in resultado.tabelas["abastecimentos"].itertuples():
        assert linha.litros == pytest.approx(verdade[linha.id], abs=0.02)

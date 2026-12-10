"""Testes do simulador de operação, da exportação e dos erros plantados.

Usam uma tabela de preços pequena e inventada (4 semanas), para não
depender do arquivo real da ANP.
"""

import random
from collections import defaultdict
from datetime import date, timedelta

import pandas as pd
import pytest

from frota.negocio.frete import calcular_frete
from frota.simulador import config
from frota.simulador.cadastros import gerar_cadastros
from frota.simulador.erros import plantar_erros
from frota.simulador.exportar import (
    moeda_br,
    montar_arquivos_de_origem,
    numero_br,
    salvar_arquivos_de_origem,
)
from frota.simulador.operacao import preco_da_semana, simular_operacao

PRIMEIRA_SEGUNDA = date(2026, 1, 5)


@pytest.fixture(scope="module")
def precos():
    return {
        (PRIMEIRA_SEGUNDA + timedelta(weeks=semana), "SANTOS"): 6.40 + semana * 0.05
        for semana in range(4)
    }


@pytest.fixture(scope="module")
def cadastros():
    return gerar_cadastros()


@pytest.fixture(scope="module")
def operacao(cadastros, precos):
    return simular_operacao(cadastros, precos)


# --- Preço do diesel -------------------------------------------------------


def test_preco_da_semana_acha_a_segunda_feira(precos):
    quarta = PRIMEIRA_SEGUNDA + timedelta(days=2)
    assert preco_da_semana(precos, quarta, "SANTOS") == pytest.approx(6.40)


def test_preco_de_semana_sem_dado_gera_erro(precos):
    with pytest.raises(KeyError):
        preco_da_semana(precos, date(2030, 1, 1), "SANTOS")


# --- Regras da operação ----------------------------------------------------


def test_mesma_semente_gera_a_mesma_operacao(cadastros, precos):
    assert simular_operacao(cadastros, precos, 1) == simular_operacao(cadastros, precos, 1)


def test_viagens_dentro_do_periodo_dos_precos(operacao):
    ultimo_dia = PRIMEIRA_SEGUNDA + timedelta(weeks=4) - timedelta(days=1)
    for viagem in operacao.viagens:
        assert PRIMEIRA_SEGUNDA <= viagem.data_saida.date() <= ultimo_dia


def test_nao_ha_viagens_aos_domingos(operacao):
    assert all(viagem.data_saida.weekday() != 6 for viagem in operacao.viagens)


def test_chegada_depois_da_saida(operacao):
    assert all(viagem.data_chegada > viagem.data_saida for viagem in operacao.viagens)


def test_frete_segue_a_regra_de_negocio(operacao, cadastros):
    rotas = {rota.id: rota for rota in cadastros.rotas}
    for viagem in operacao.viagens:
        rota = rotas[viagem.rota_id]
        esperado = calcular_frete(rota.distancia_ida_km, viagem.tarifa_por_km, rota.pedagio_ida_volta)
        assert viagem.frete_cobrado == pytest.approx(esperado)


def test_viagem_congela_a_tarifa_do_cliente(operacao, cadastros):
    clientes = {cliente.id: cliente for cliente in cadastros.clientes}
    for viagem in operacao.viagens:
        assert viagem.tarifa_por_km == clientes[viagem.cliente_id].tarifa_por_km


def test_ninguem_faz_duas_viagens_no_mesmo_dia(operacao):
    caminhoes_por_dia = defaultdict(list)
    motoristas_por_dia = defaultdict(list)
    for viagem in operacao.viagens:
        dia = viagem.data_saida.date()
        caminhoes_por_dia[dia].append(viagem.caminhao_id)
        motoristas_por_dia[dia].append(viagem.motorista_id)
    for dia in caminhoes_por_dia:
        assert len(set(caminhoes_por_dia[dia])) == len(caminhoes_por_dia[dia])
        assert len(set(motoristas_por_dia[dia])) == len(motoristas_por_dia[dia])


def test_um_abastecimento_por_viagem_logo_depois_da_chegada(operacao):
    viagens = {viagem.id: viagem for viagem in operacao.viagens}
    assert len(operacao.abastecimentos) == len(operacao.viagens)
    for abastecimento in operacao.abastecimentos:
        viagem = viagens[abastecimento.viagem_id]
        assert viagem.data_chegada < abastecimento.data <= viagem.data_chegada + timedelta(hours=1)
        assert abastecimento.caminhao_id == viagem.caminhao_id


def test_odometro_so_aumenta(operacao):
    ultimo = {}
    for abastecimento in operacao.abastecimentos:
        anterior = ultimo.get(abastecimento.caminhao_id, 0)
        assert abastecimento.odometro_km > anterior
        ultimo[abastecimento.caminhao_id] = abastecimento.odometro_km


def test_preventiva_quando_passa_de_multiplo_de_20_mil_km(operacao):
    for manutencao in operacao.manutencoes:
        if manutencao.tipo == "preventiva":
            # O odômetro registrado já passou de um múltiplo de 20.000 km,
            # mas há no máximo uma viagem (340 km) de distância dele.
            assert manutencao.odometro_km % config.KM_ENTRE_PREVENTIVAS < 400


# --- Anomalias plantadas ---------------------------------------------------


def _consumo_por(chave, operacao, cadastros):
    """km/l total agrupado por uma chave (caminhão ou motorista)."""
    viagens = {viagem.id: viagem for viagem in operacao.viagens}
    rotas = {rota.id: rota for rota in cadastros.rotas}
    km, litros = defaultdict(float), defaultdict(float)
    for abastecimento in operacao.abastecimentos:
        viagem = viagens[abastecimento.viagem_id]
        grupo = chave(viagem)
        km[grupo] += rotas[viagem.rota_id].distancia_ida_km * 2
        litros[grupo] += abastecimento.litros
    return {grupo: km[grupo] / litros[grupo] for grupo in km}


def test_caminhao_com_defeito_piora_o_consumo(cadastros, precos):
    operacao = simular_operacao(cadastros, precos)
    rotas = {rota.id: rota for rota in cadastros.rotas}
    viagens = {viagem.id: viagem for viagem in operacao.viagens}
    defeituoso = [
        a for a in operacao.abastecimentos if a.caminhao_id == config.CAMINHAO_COM_DEFEITO
    ]
    metade = len(defeituoso) // 2

    def km_por_litro(abastecimentos):
        km = sum(rotas[viagens[a.viagem_id].rota_id].distancia_ida_km * 2 for a in abastecimentos)
        return km / sum(a.litros for a in abastecimentos)

    assert km_por_litro(defeituoso[metade:]) < km_por_litro(defeituoso[:metade])


def test_motorista_fraudador_tem_o_pior_consumo(operacao, cadastros):
    consumo = _consumo_por(lambda viagem: viagem.motorista_id, operacao, cadastros)
    assert min(consumo, key=consumo.get) == config.MOTORISTA_FRAUDADOR


# --- Exportação ------------------------------------------------------------


def test_formatos_brasileiros():
    assert numero_br(6.4, 2) == "6,40"
    assert moeda_br(3200.5) == "R$ 3.200,50"
    assert moeda_br(-15) == "-R$ 15,00"


def test_cartao_combustivel_identifica_pela_placa(operacao, cadastros):
    arquivos = montar_arquivos_de_origem(operacao, cadastros, random.Random(0))
    placas = {caminhao.placa for caminhao in cadastros.caminhoes}
    assert "caminhao_id" not in arquivos["abastecimentos"].columns
    assert set(arquivos["abastecimentos"]["placa"]) <= placas


def test_arquivos_salvos_com_o_formato_de_cada_sistema(operacao, cadastros, tmp_path):
    arquivos = montar_arquivos_de_origem(operacao, cadastros, random.Random(0))
    salvar_arquivos_de_origem(arquivos, pasta=tmp_path)
    abastecimentos = pd.read_csv(
        tmp_path / "abastecimentos.csv", sep=";", encoding="latin-1", dtype=str
    )
    assert len(abastecimentos) == len(operacao.abastecimentos)
    assert "," in abastecimentos.loc[0, "litros"]


# --- Erros plantados -------------------------------------------------------


@pytest.fixture(scope="module")
def com_erros(operacao, cadastros):
    arquivos = montar_arquivos_de_origem(operacao, cadastros, random.Random(0))
    placas = {caminhao.placa for caminhao in cadastros.caminhoes}
    sujos, gabarito = plantar_erros(arquivos, placas, random.Random(0))
    return arquivos, sujos, gabarito, placas


def test_gabarito_tem_todos_os_tipos_de_erro(com_erros):
    _, _, gabarito, _ = com_erros
    assert set(gabarito["tipo_erro"]) == {
        "chegada_antes_da_saida",
        "placa_mal_formatada",
        "litros_ausente",
        "odometro_digitado_errado",
        "data_formato_diferente",
        "duplicado",
        "placa_inexistente",
        "valor_negativo",
    }


def test_duplicados_aumentam_o_numero_de_linhas(com_erros):
    limpos, sujos, gabarito, _ = com_erros
    for tabela in ["abastecimentos", "manutencoes"]:
        duplicados = gabarito[
            (gabarito["tabela"] == tabela) & (gabarito["tipo_erro"] == "duplicado")
        ]
        assert len(sujos[tabela]) == len(limpos[tabela]) + len(duplicados)


def test_cada_erro_do_gabarito_esta_mesmo_no_arquivo(com_erros):
    _, sujos, gabarito, placas = com_erros
    abastecimentos = sujos["abastecimentos"].set_index("id_transacao")
    for erro in gabarito[gabarito["tabela"] == "abastecimentos"].itertuples():
        linha = abastecimentos.loc[erro.identificador]
        if erro.tipo_erro == "duplicado":
            assert len(linha) == 2
        elif erro.tipo_erro == "litros_ausente":
            assert linha["litros"] == ""
        elif erro.tipo_erro == "placa_mal_formatada":
            assert "-" in linha["placa"]

    manutencoes = sujos["manutencoes"].set_index("os")
    for erro in gabarito[gabarito["tabela"] == "manutencoes"].itertuples():
        linha = manutencoes.loc[erro.identificador]
        if erro.tipo_erro == "placa_inexistente":
            assert linha["placa"] not in placas
        elif erro.tipo_erro == "valor_negativo":
            assert linha["valor"].startswith("-")


def test_plantar_erros_nao_altera_os_arquivos_originais(com_erros, operacao, cadastros):
    limpos, _, _, _ = com_erros
    novos = montar_arquivos_de_origem(operacao, cadastros, random.Random(0))
    for nome in limpos:
        pd.testing.assert_frame_equal(limpos[nome], novos[nome])

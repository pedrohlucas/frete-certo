"""Testes do simulador de cadastros."""

import pandas as pd

from frota.simulador import config
from frota.simulador.cadastros import gerar_cadastros, salvar_cadastros


def test_quantidades_seguem_a_configuracao():
    cadastros = gerar_cadastros()
    assert len(cadastros.caminhoes) == config.NUM_CAMINHOES
    assert len(cadastros.motoristas) == config.NUM_MOTORISTAS
    assert len(cadastros.clientes) == config.NUM_CLIENTES
    assert len(cadastros.rotas) == 3


def test_mesma_semente_gera_os_mesmos_dados():
    assert gerar_cadastros(semente=7) == gerar_cadastros(semente=7)


def test_sementes_diferentes_geram_dados_diferentes():
    assert gerar_cadastros(semente=1) != gerar_cadastros(semente=2)


def test_placas_e_cnpjs_sao_unicos():
    cadastros = gerar_cadastros()
    placas = [caminhao.placa for caminhao in cadastros.caminhoes]
    cnpjs = [cliente.cnpj for cliente in cadastros.clientes]
    assert len(set(placas)) == len(placas)
    assert len(set(cnpjs)) == len(cnpjs)


def test_placas_no_padrao_mercosul():
    # Padrão Mercosul: 3 letras, 1 número, 1 letra, 2 números (ex.: ABC1D23)
    for caminhao in gerar_cadastros().caminhoes:
        placa = caminhao.placa
        assert len(placa) == 7
        assert placa[:3].isalpha() and placa[3].isdigit()
        assert placa[4].isalpha() and placa[5:].isdigit()


def test_todo_cliente_fica_numa_cidade_atendida():
    cadastros = gerar_cadastros()
    destinos = {rota.destino for rota in cadastros.rotas}
    for cliente in cadastros.clientes:
        assert cliente.cidade in destinos


def test_tarifas_dentro_da_faixa_negociavel():
    for cliente in gerar_cadastros().clientes:
        assert (
            config.TARIFA_MINIMA_POR_KM
            <= cliente.tarifa_por_km
            <= config.TARIFA_MAXIMA_POR_KM
        )


def test_consumo_de_referencia_realista_para_caminhao_pesado():
    for caminhao in gerar_cadastros().caminhoes:
        assert 2.0 <= caminhao.consumo_referencia_km_l <= 3.5


def test_salvar_cria_um_csv_por_cadastro(tmp_path):
    # tmp_path é uma pasta temporária que o pytest cria e apaga sozinho.
    cadastros = gerar_cadastros()
    salvar_cadastros(cadastros, pasta=tmp_path)

    for nome in ["rotas", "caminhoes", "motoristas", "clientes"]:
        assert (tmp_path / f"{nome}.csv").exists()

    caminhoes = pd.read_csv(tmp_path / "caminhoes.csv")
    assert len(caminhoes) == config.NUM_CAMINHOES

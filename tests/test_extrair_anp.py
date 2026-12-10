"""Testes do extrator de preços de diesel da ANP.

Os testes usam um arquivo pequeno, escrito aqui mesmo, no formato oficial
da ANP (separador ";", decimal com vírgula, data dd/mm/aaaa). Assim o teste
não depende de internet nem do arquivo real.
"""

import pandas as pd
import pytest

from frota.pipeline.extrair_anp import extrair_precos_diesel, normalizar_texto

CABECALHO = (
    "Regiao - Sigla;Estado - Sigla;Municipio;Revenda;CNPJ da Revenda;Nome da Rua;"
    "Numero Rua;Complemento;Bairro;Cep;Produto;Data da Coleta;Valor de Venda;"
    "Valor de Compra;Unidade de Medida;Bandeira"
)


def linha(uf: str, municipio: str, produto: str, data: str, preco: str) -> str:
    return (
        f"SE;{uf};{municipio};POSTO X;00.000.000/0001-00;RUA A;1;;CENTRO;"
        f"00000-000;{produto};{data};{preco};;R$ / litro;BRANCA"
    )


@pytest.fixture
def pasta_com_arquivo(tmp_path):
    linhas = [
        CABECALHO,
        # Semana de 05/01/2026 (segunda-feira): dois postos em Santos
        linha("SP", "SANTOS", "DIESEL S10", "05/01/2026", "6,10"),
        linha("SP", "SANTOS", "DIESEL S10", "07/01/2026", "6,30"),
        # Nome com acento precisa ser reconhecido
        linha("SP", "SÃO PAULO", "DIESEL S10", "06/01/2026", "6,00"),
        # Semana seguinte
        linha("SP", "SANTOS", "DIESEL S10", "12/01/2026", "6,50"),
        # Devem ser ignorados: outro produto, outro município, outro estado
        linha("SP", "SANTOS", "DIESEL", "05/01/2026", "5,90"),
        linha("SP", "SANTOS", "GNV", "05/01/2026", "4,99"),
        linha("SP", "SOROCABA", "DIESEL S10", "05/01/2026", "6,20"),
        linha("RS", "CAMPINAS DO SUL", "DIESEL S10", "05/01/2026", "6,80"),
        # Preço inválido deve ser descartado
        linha("SP", "SANTOS", "DIESEL S10", "08/01/2026", "sem preço"),
    ]
    (tmp_path / "01-dados-abertos-precos-diesel-gnv.csv").write_text(
        "\n".join(linhas), encoding="utf-8"
    )
    return tmp_path


def test_normalizar_texto_remove_acento_e_espacos():
    assert normalizar_texto("  São   Paulo ") == "SAO PAULO"


def test_mediana_semanal_por_municipio(pasta_com_arquivo):
    precos = extrair_precos_diesel(pasta_com_arquivo)

    santos_semana_1 = precos[
        (precos["municipio"] == "SANTOS")
        & (precos["semana_inicio"] == pd.Timestamp("2026-01-05"))
    ].iloc[0]
    # Dois postos: 6,10 e 6,30. A mediana de dois valores é o ponto do meio.
    assert santos_semana_1["preco_mediano_litro"] == pytest.approx(6.20)
    assert santos_semana_1["quantidade_postos"] == 2


def test_mediana_ignora_posto_fora_da_curva(tmp_path):
    # Caso real de Campinas em janeiro/2026: a maioria perto de R$ 6,
    # mas dois postos a R$ 8,19. A média daria R$ 6,57; a mediana, R$ 6,39.
    precos_coletados = [
        "5,69", "5,89", "5,99", "6,09", "6,29", "6,39",
        "6,39", "6,44", "6,49", "6,79", "8,19", "8,19",
    ]
    linhas = [CABECALHO] + [
        linha("SP", "CAMPINAS", "DIESEL S10", "20/01/2026", preco)
        for preco in precos_coletados
    ]
    (tmp_path / "campinas.csv").write_text("\n".join(linhas), encoding="utf-8")

    precos = extrair_precos_diesel(tmp_path)
    assert precos.iloc[0]["preco_mediano_litro"] == pytest.approx(6.39)


def test_ignora_outros_produtos_municipios_e_estados(pasta_com_arquivo):
    precos = extrair_precos_diesel(pasta_com_arquivo)
    assert set(precos["municipio"]) == {"SANTOS", "SAO PAULO"}
    # Santos (2 semanas) + São Paulo (1 semana)
    assert len(precos) == 3


def test_arquivo_sem_coluna_obrigatoria_gera_erro(tmp_path):
    (tmp_path / "quebrado.csv").write_text("Municipio;Produto\nSANTOS;DIESEL S10")
    with pytest.raises(ValueError, match="colunas obrigatórias ausentes"):
        extrair_precos_diesel(tmp_path)


def test_arquivo_sem_diesel_s10_gera_erro(tmp_path):
    conteudo = "\n".join([CABECALHO, linha("SP", "SANTOS", "GNV", "05/01/2026", "4,99")])
    (tmp_path / "so-gnv.csv").write_text(conteudo, encoding="utf-8")
    with pytest.raises(ValueError, match="DIESEL S10"):
        extrair_precos_diesel(tmp_path)


def test_pasta_vazia_gera_erro(tmp_path):
    with pytest.raises(FileNotFoundError):
        extrair_precos_diesel(tmp_path)

"""Ponto de entrada do simulador.

Uso, a partir da raiz do projeto (depois de rodar o extrator da ANP):

    python -m frota.simulador
"""

import random

from frota.simulador import config
from frota.simulador.cadastros import gerar_cadastros, salvar_cadastros
from frota.simulador.erros import plantar_erros
from frota.simulador.exportar import (
    montar_arquivos_de_origem,
    salvar_arquivos_de_origem,
    salvar_gabarito,
)
from frota.simulador.operacao import carregar_precos_diesel, simular_operacao


def main() -> None:
    cadastros = gerar_cadastros(config.SEMENTE)
    salvar_cadastros(cadastros)

    operacao = simular_operacao(cadastros, carregar_precos_diesel(), config.SEMENTE)

    # Cada etapa usa o seu próprio gerador aleatório. Assim, mudar a forma de
    # plantar erros não muda as viagens simuladas, e vice-versa.
    arquivos = montar_arquivos_de_origem(operacao, cadastros, random.Random(config.SEMENTE + 1))
    placas = {caminhao.placa for caminhao in cadastros.caminhoes}
    arquivos_sujos, erros = plantar_erros(arquivos, placas, random.Random(config.SEMENTE + 2))

    salvar_arquivos_de_origem(arquivos_sujos)
    salvar_gabarito(operacao, erros)

    pasta = config.PASTA_SAIDA.as_posix()
    print(f"Dados brutos gerados em {pasta}/:")
    print(f"  cadastros: {len(cadastros.caminhoes)} caminhões, "
          f"{len(cadastros.motoristas)} motoristas, {len(cadastros.clientes)} clientes")
    print(f"  {len(operacao.viagens)} viagens, {len(operacao.abastecimentos)} abastecimentos, "
          f"{len(operacao.manutencoes)} manutenções")
    print(f"Gabarito em {config.PASTA_GABARITO.as_posix()}/: {len(erros)} erros plantados")


if __name__ == "__main__":
    main()

"""Ponto de entrada do simulador.

Uso, a partir da raiz do projeto:

    python -m frota.simulador
"""

from frota.simulador import config
from frota.simulador.cadastros import gerar_cadastros, salvar_cadastros


def main() -> None:
    cadastros = gerar_cadastros()
    salvar_cadastros(cadastros)
    print(f"Cadastros gerados em {config.PASTA_SAIDA.as_posix()}/:")
    print(f"  {len(cadastros.rotas)} rotas")
    print(f"  {len(cadastros.caminhoes)} caminhões")
    print(f"  {len(cadastros.motoristas)} motoristas")
    print(f"  {len(cadastros.clientes)} clientes")


if __name__ == "__main__":
    main()

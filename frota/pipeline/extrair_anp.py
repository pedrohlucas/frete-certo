"""Extração dos preços de diesel da ANP.

Fonte: Série Histórica de Preços de Combustíveis (Levantamento de Preços de
Combustíveis da ANP). Cada linha do arquivo é o preço de um combustível num
posto (revenda), numa data de coleta.

O site da ANP bloqueia downloads automáticos. Por isso os arquivos são
baixados manualmente e colocados na pasta de entrada (landing zone)
``data/raw/anp/``. Este módulo lê essa pasta, filtra o que nos interessa e
calcula o preço mediano semanal por município.

Uso, a partir da raiz do projeto:

    python -m frota.pipeline.extrair_anp
"""

import unicodedata
from pathlib import Path

import pandas as pd

PASTA_ENTRADA = Path("data") / "raw" / "anp"
ARQUIVO_SAIDA = Path("data") / "staging" / "preco_diesel_anp.csv"

# Colunas do arquivo, conforme os metadados oficiais da ANP.
COLUNA_UF = "Estado - Sigla"
COLUNA_MUNICIPIO = "Municipio"
COLUNA_PRODUTO = "Produto"
COLUNA_DATA = "Data da Coleta"
COLUNA_PRECO = "Valor de Venda"
COLUNAS_OBRIGATORIAS = [COLUNA_UF, COLUNA_MUNICIPIO, COLUNA_PRODUTO, COLUNA_DATA, COLUNA_PRECO]

# Caminhões fabricados a partir de 2012 usam diesel S10.
PRODUTO_ALVO = "DIESEL S10"
UF_ALVO = "SP"
# Escritos sem acento e em maiúsculas, que é como normalizamos os nomes.
MUNICIPIOS_ALVO = {"SANTOS", "SAO PAULO", "GUARULHOS", "CAMPINAS"}

# Arquivos de órgãos públicos aparecem em UTF-8 ou em Latin-1.
# Latin-1 fica por último porque ele aceita qualquer byte (nunca falha).
CODIFICACOES = ["utf-8-sig", "latin-1"]


def normalizar_texto(texto: str) -> str:
    """Remove acentos e espaços extras e põe em maiúsculas.

    Exemplo: "  São Paulo " vira "SAO PAULO". Assim, comparações não falham
    por causa de acento, maiúscula ou espaço sobrando.
    """
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(sem_acento.upper().split())


def ler_arquivo_anp(caminho: Path) -> pd.DataFrame:
    """Lê um arquivo da ANP exatamente como veio, com todas as colunas como texto."""
    for codificacao in CODIFICACOES:
        try:
            return pd.read_csv(caminho, sep=";", dtype=str, encoding=codificacao)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Não foi possível ler {caminho} com as codificações {CODIFICACOES}.")


def validar_colunas(tabela: pd.DataFrame, origem: str) -> None:
    """Garante que o arquivo tem as colunas de que precisamos.

    Se a ANP mudar o formato, preferimos parar com uma mensagem clara a
    seguir em frente com dados errados.
    """
    faltando = [coluna for coluna in COLUNAS_OBRIGATORIAS if coluna not in tabela.columns]
    if faltando:
        raise ValueError(
            f"{origem}: colunas obrigatórias ausentes: {faltando}. "
            f"Colunas encontradas: {list(tabela.columns)}"
        )


def limpar(tabela: pd.DataFrame) -> pd.DataFrame:
    """Padroniza textos, converte a data e o preço para os tipos certos."""
    limpa = pd.DataFrame(
        {
            "uf": tabela[COLUNA_UF].fillna("").map(normalizar_texto),
            "municipio": tabela[COLUNA_MUNICIPIO].fillna("").map(normalizar_texto),
            "produto": tabela[COLUNA_PRODUTO].fillna("").map(normalizar_texto),
            # Datas no padrão brasileiro: dia/mês/ano.
            "data_coleta": pd.to_datetime(
                tabela[COLUNA_DATA], format="%d/%m/%Y", errors="coerce"
            ),
            # Preço no padrão brasileiro: "6,19" vira 6.19.
            "preco_litro": pd.to_numeric(
                tabela[COLUNA_PRECO].str.replace(",", ".", regex=False),
                errors="coerce",
            ),
        }
    )
    # Linhas sem data ou sem preço válidos não servem para calcular o preço.
    return limpa.dropna(subset=["data_coleta", "preco_litro"])


def filtrar(tabela: pd.DataFrame) -> pd.DataFrame:
    """Mantém só o diesel S10 dos municípios das nossas rotas, em SP.

    O filtro por UF é necessário porque existem municípios com nomes
    parecidos em outros estados.
    """
    produtos_encontrados = set(tabela["produto"])
    if PRODUTO_ALVO not in produtos_encontrados:
        raise ValueError(
            f"Produto '{PRODUTO_ALVO}' não encontrado. "
            f"Produtos no arquivo: {sorted(produtos_encontrados)}"
        )
    filtro = (
        (tabela["uf"] == UF_ALVO)
        & (tabela["municipio"].isin(MUNICIPIOS_ALVO))
        & (tabela["produto"] == PRODUTO_ALVO)
    )
    return tabela[filtro]


def agregar_por_semana(tabela: pd.DataFrame) -> pd.DataFrame:
    """Calcula o preço mediano do litro por município e semana (semana começa na segunda).

    Usamos a mediana, e não a média, porque o levantamento da ANP tem postos
    com preços muito fora da curva (ex.: R$ 8,19 numa semana em que a
    mediana de Campinas foi R$ 6,39). A média seria puxada por esses
    poucos postos; a mediana não. Decidido em 2026-12-10.
    """
    com_semana = tabela.assign(
        semana_inicio=tabela["data_coleta"]
        - pd.to_timedelta(tabela["data_coleta"].dt.day_of_week, unit="D")
    )
    resultado = (
        com_semana.groupby(["semana_inicio", "municipio"], as_index=False)
        .agg(
            preco_mediano_litro=("preco_litro", "median"),
            quantidade_postos=("preco_litro", "size"),
        )
        .sort_values(["semana_inicio", "municipio"], ignore_index=True)
    )
    resultado["preco_mediano_litro"] = resultado["preco_mediano_litro"].round(3)
    return resultado


def extrair_precos_diesel(pasta: Path = PASTA_ENTRADA) -> pd.DataFrame:
    """Lê todos os CSVs da pasta de entrada e devolve o preço mediano semanal do diesel."""
    arquivos = sorted(pasta.glob("*.csv"))
    if not arquivos:
        raise FileNotFoundError(
            f"Nenhum arquivo CSV em {pasta}. Baixe os arquivos de diesel da ANP "
            "e coloque nessa pasta."
        )
    partes = []
    for arquivo in arquivos:
        bruto = ler_arquivo_anp(arquivo)
        validar_colunas(bruto, origem=arquivo.name)
        partes.append(filtrar(limpar(bruto)))
    return agregar_por_semana(pd.concat(partes, ignore_index=True))


def main() -> None:
    precos = extrair_precos_diesel()
    ARQUIVO_SAIDA.parent.mkdir(parents=True, exist_ok=True)
    precos.to_csv(ARQUIVO_SAIDA, index=False, encoding="utf-8")
    print(f"{len(precos)} linhas (semana × município) salvas em {ARQUIVO_SAIDA.as_posix()}")


if __name__ == "__main__":
    main()

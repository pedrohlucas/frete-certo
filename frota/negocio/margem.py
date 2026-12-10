"""Regras de negócio relacionadas à margem das viagens."""


def calcular_margem(
    frete: float,
    diesel: float,
    pedagio: float,
    motorista: float,
    manutencao: float,
) -> float:
    """Calcula a margem de uma viagem, em reais.

    A margem é o que sobra do frete cobrado depois de pagar
    todos os custos da viagem.

    Args:
        frete: valor cobrado do cliente pela viagem (R$).
        diesel: gasto com combustível na ida e na volta (R$).
        pedagio: gasto com pedágios (R$).
        motorista: pagamento do motorista pela viagem (R$).
        manutencao: custo de manutenção atribuído à viagem (R$).

    Returns:
        A margem em reais. Um valor negativo indica prejuízo.
    """
    custo_total = diesel + pedagio + motorista + manutencao
    return frete - custo_total


def calcular_margem_percentual(margem: float, frete: float) -> float:
    """Calcula a margem como porcentagem do frete.

    Exemplo: margem de R$ 622 sobre um frete de R$ 2.510 dá cerca de 24,8%.

    Args:
        margem: margem da viagem em reais (resultado de ``calcular_margem``).
        frete: valor cobrado do cliente pela viagem (R$).

    Returns:
        A margem em porcentagem (24.8 significa 24,8%).

    Raises:
        ValueError: se o frete for zero ou negativo, porque não existe
            porcentagem de um frete que não foi cobrado.
    """
    if frete <= 0:
        raise ValueError(f"O frete precisa ser maior que zero (recebido: {frete}).")
    return margem / frete * 100

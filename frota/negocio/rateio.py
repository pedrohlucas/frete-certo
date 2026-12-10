"""Regras de rateio: como dividir custos compartilhados entre as viagens."""


def ratear_manutencao_por_km(
    custo_manutencao_mes: float,
    km_rodados_mes: float,
    km_rodados_viagem: float,
) -> float:
    """Calcula a parte da manutenção do mês que cabe a uma viagem, em reais.

    Regra (docs/modelo-de-dados.md, regra 3): o custo de manutenção do
    caminhão no mês é dividido pelos km que ele rodou no mês, e cada viagem
    paga proporcionalmente aos km que rodou.

    Exemplo: R$ 3.000 de manutenção em 6.000 km no mês dá R$ 0,50/km.
    Uma viagem de 340 km recebe R$ 170.

    Args:
        custo_manutencao_mes: total gasto com manutenção do caminhão no mês (R$).
        km_rodados_mes: total de km rodados pelo caminhão no mês.
        km_rodados_viagem: km rodados na viagem (ida + volta).

    Returns:
        O custo de manutenção atribuído à viagem (R$).

    Raises:
        ValueError: se os km do mês forem zero ou negativos.
    """
    if km_rodados_mes <= 0:
        raise ValueError(
            f"Os km rodados no mês precisam ser maiores que zero (recebido: {km_rodados_mes})."
        )
    custo_por_km = custo_manutencao_mes / km_rodados_mes
    return custo_por_km * km_rodados_viagem

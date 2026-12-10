"""Regras de negócio para calcular o preço do frete.

Modelo adotado (ver docs/definicao-do-problema.md): carga fechada.
Cada viagem atende um único cliente, e o caminhão volta vazio.

    Frete = tarifa por km × km rodados (ida + volta) + pedágios
"""


def calcular_km_rodados(distancia_ida_km: float) -> float:
    """Calcula os km rodados numa viagem de carga fechada.

    O caminhão vai até o cliente e volta vazio, então roda
    a distância duas vezes.

    Args:
        distancia_ida_km: distância da origem até o cliente (km).

    Returns:
        Total de km rodados (ida + volta).

    Raises:
        ValueError: se a distância for zero ou negativa.
    """
    if distancia_ida_km <= 0:
        raise ValueError(
            f"A distância precisa ser maior que zero (recebido: {distancia_ida_km})."
        )
    return distancia_ida_km * 2


def calcular_frete(
    distancia_ida_km: float,
    tarifa_por_km: float,
    pedagio: float,
) -> float:
    """Calcula o valor do frete cobrado do cliente, em reais.

    Args:
        distancia_ida_km: distância da origem até o cliente (km).
        tarifa_por_km: valor cobrado por km rodado (R$/km).
        pedagio: total de pedágios da viagem, repassado ao cliente (R$).

    Returns:
        O valor do frete em reais.
    """
    km_rodados = calcular_km_rodados(distancia_ida_km)
    return tarifa_por_km * km_rodados + pedagio

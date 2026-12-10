"""Indicadores de desempenho dos caminhões."""


def calcular_custo_por_km(custo_total: float, km_rodados: float) -> float:
    """Calcula quanto custa rodar cada km, em reais por km.

    Args:
        custo_total: soma dos custos no período ou na viagem (R$).
        km_rodados: km rodados no mesmo período ou viagem.

    Returns:
        O custo por km (R$/km).

    Raises:
        ValueError: se os km rodados forem zero ou negativos.
    """
    if km_rodados <= 0:
        raise ValueError(
            f"Os km rodados precisam ser maiores que zero (recebido: {km_rodados})."
        )
    return custo_total / km_rodados


def calcular_consumo_km_por_litro(km_rodados: float, litros: float) -> float:
    """Calcula o consumo de combustível, em km por litro.

    Um caminhão pesado costuma fazer entre 2 e 3,5 km/l. Um consumo
    bem abaixo da média do caminhão pode indicar defeito mecânico ou
    desvio de combustível.

    Args:
        km_rodados: km rodados no período.
        litros: litros abastecidos no mesmo período.

    Returns:
        O consumo em km/l.

    Raises:
        ValueError: se os litros forem zero ou negativos.
    """
    if litros <= 0:
        raise ValueError(f"Os litros precisam ser maiores que zero (recebido: {litros}).")
    return km_rodados / litros

"""按一个周期搬走的全部电荷除以允许的压降来定电容，不再去试。"""


def need(wave: list[float], pins: int, limit: float) -> float:
    return sum(wave) * 20e-12 / limit

"""练习 decap：片上至少要多大的电容，电源才不会低过 limit 伏。

pulse.droop(cdie, pins, wave) 返回最后一个周期里每 20 ps 的片上电压；电源是 pulse.VDD。电容越大，掉得越少。
"""
from pulse import VDD, droop


def need(wave: list[float], pins: int, limit: float) -> float:
    """wave：一个周期的电流，安；pins：电源和地各有几根引脚；limit：最多允许低多少伏。返回电容，单位法，误差不超过 3%。"""
    # 要补的部分：先按“这一阵电流搬走的电荷 ÷ 允许的压降”估一个数，再用 droop 一次次试，把它夹在够和不够之间
    return 0.0

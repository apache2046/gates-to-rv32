"""练习 cv：不切开硅片，只量电容，看出 P 阱在不同深度掺了多少。

结反着加的电压越大，耗尽层越往 P 阱深处伸。电压多加一点点，边缘就往里挪一点点，
新露出来的那一薄层杂质正好等于多出来的电荷：所以每个电压点告诉你一个深度上的掺杂。
N+ 那一侧掺得浓得多，耗尽层几乎全在 P 阱里。
"""
from __future__ import annotations

from silicon import EPS_SI, Q                 # noqa: F401  两个常数都用得上


def profile(volts: list[float], farads: list[float], area: float) -> list[tuple[float, float]]:
    """volts：P 区对 N 区的电压，从 0 往负的方向走。farads：每个电压下量到的电容，法。
    area：结的面积，平方厘米。返回 [(深度 厘米, 那里的掺杂 /cm3), …]，首尾两点可以不给。"""
    out = []
    for k in range(1, len(volts) - 1):
        depth = 1e-5                          # 改这里：耗尽层就是一只平板电容
        doping = 1e17                         # 改这里：1 / C^2 随电压变化的快慢里藏着它
        out.append((depth, doping))
    return out

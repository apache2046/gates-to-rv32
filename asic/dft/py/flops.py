"""普通触发器和扫描触发器比一比：面积、存下的是什么、建立时间。数字都从工艺库的 .lib 里查。

    python3 py/flops.py dfxtp_1 sdfxtp_1 edfxtp_1 sedfxtp_1
"""
from __future__ import annotations

import sys

from netlist import PREFIX, ROOT, read_liberty

sys.path.insert(0, str(ROOT / "tools"))
import libview  # noqa: E402
import pdks  # noqa: E402

SLEW, LOAD = 0.1, 0.005                                          # 输入和时钟的转换时间 0.1 ns，输出负载 5 fF


def main() -> int:
    p = pdks.get("sky130")
    libview.P = p
    lib, ours = libview.load(pdks.corner_file(p, "tt")), read_liberty()
    print("型号        面积 µm²  建立时间 ns  时钟沿到输出 ns  时钟沿上存下的是")
    for n in sys.argv[1:]:
        t = {k: v for k, (_, v) in libview.point(lib, n, SLEW, LOAD).items()}
        c = ours[PREFIX + n]
        print(f"{n:<10}{c['area']:>8.2f}{max(t['setup_rise'], t['setup_fall']):>11.3f}{max(t['clk_to_q_rise'], t['clk_to_q_fall']):>15.3f}       {c['next']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

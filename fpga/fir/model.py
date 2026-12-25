"""滤波器的参考模型：算出系数，造一段输入，算出每个应当的输出。

    python3 model.py build            写 build/x.hex 和 build/y.hex，测试台读它们
    python3 model.py --coef           系数从哪里来；和 fir_pkg.sv 里的核对
    python3 model.py --gain 5 100     每 5 个样本、每 100 个样本来回一次的信号，过去以后还剩多少
"""
from __future__ import annotations

import cmath
import math
import random
import re
import sys
from pathlib import Path

N = 16


def coefficients() -> list[int]:
    """中间大、两头小的一座小山（正弦的平方），调到加起来正好 32768，也就是 1"""
    w = [math.sin(math.pi * (k + 0.5) / N) ** 2 for k in range(N)]
    c = [round(32768 * a / sum(w)) for a in w]
    c[N // 2 - 1] += (32768 - sum(c)) // 2              # 四舍五入差的几格，补在正中间的两个上
    c[N // 2] += 32768 - sum(c)
    return c


def fir(x: list[int], c: list[int]) -> list[int]:
    """y[n] = c0 x[n] + c1 x[n-1] + … ，整数运算，最后加半格再右移 15 位"""
    return [(sum(c[k] * x[n - k] for k in range(N) if n >= k) + 16384) >> 15 for n in range(len(x))]


def stimulus() -> list[int]:
    r = random.Random(16)
    x = [16384] + [0] * 19                                                          # 一个脉冲：出来的就是系数本身
    x += [round(32768 * (0.55 * math.sin(2 * math.pi * n / 100) + 0.25 * math.sin(2 * math.pi * n / 5) + r.uniform(-0.08, 0.08))) for n in range(260)]     # 图上画的一段
    x += [32767] * 20 + [-32768] * 20 + [32767, -32768] * 10                        # 顶到头：和会不会溢出
    x += [r.randrange(-32768, 32768) for _ in range(400)]
    return x


def main() -> int:
    c = coefficients()
    if "--coef" in sys.argv:
        have = [int(v) for v in re.findall(r"16'd(\d+)", (Path(__file__).parent / "fir_pkg.sv").read_text(encoding="utf-8"))]
        print("系数 " + " ".join(map(str, c)) + f"，加起来 {sum(c)}")
        print("PASS  和 fir_pkg.sv 里的一样" if have == c and c == c[::-1] and min(c) > 0 else "FAIL  和 fir_pkg.sv 里的不一样")
        return 0 if have == c else 1
    if "--gain" in sys.argv:
        for t in map(float, sys.argv[sys.argv.index("--gain") + 1:]):
            print(f"每 {t:g} 个样本来回一次：剩下 {100 * abs(sum(a * cmath.exp(-2j * math.pi * k / t) for k, a in enumerate(c))) / 32768:.1f}%")
        return 0
    x = stimulus()
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=True)
    for name, v in (("x", x), ("y", fir(x, c))):
        (out / f"{name}.hex").write_text("".join(f"{a & 0xffff:04x}\n" for a in v), encoding="ascii")
    return 0


if __name__ == "__main__":
    sys.exit(main())

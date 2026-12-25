#!/usr/bin/env python3
"""同步器平均多久出一次错（make mtbf）。

    python3 mtbf.py                                     几种时钟频率下，两级和三级同步器各多久出一次错
    python3 mtbf.py --fc 400 --fd 10 [--stages 2] [--corner ss] [-n 1]      算一种情形，一步一步写出来
    python3 mtbf.py --papers                            用同一个公式重算两篇文章里的例子，和文章里的数对照

--fc 是采样时钟的频率，--fd 是信号每秒变多少百万次，单位都是 MHz；-n 是芯片里有多少个这样的同步器。
触发器是 sky130 的 dfxtp_1，它的 τ、T_W、时钟到输出、建立时间在 tau.json 里（make tau 量出来的）。

    MTBF = e^(S/τ) / (T_W × f_c × f_d × 个数)          S = （级数 − 1）×（周期 − 时钟到输出 − 建立时间）
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

FLOP = json.loads((Path(__file__).resolve().parent / "tau.json").read_text(encoding="utf-8"))
YEAR = 365.25 * 86400
SPEED = {"tt": "典型", "ss": "慢", "ff": "快"}


def lg_mtbf(fc: float, fd: float, tau: float, tw: float, settle: float, n: int = 1) -> float:
    """MTBF（秒）的以 10 为底的对数。直接算 e^(S/τ) 会超出浮点数的范围。频率 MHz，时间 ps。"""
    return settle / tau * math.log10(math.e) - math.log10(tw * 1e-12 * fc * 1e6 * fd * 1e6 * n)


def settle_of(fc: float, stages: int, f: dict) -> float:
    """留给第一级稳定下来的时间（ps）：每多一级，就多一个周期减去触发器自己要用掉的那一截。"""
    return (stages - 1) * (1e6 / fc - f["tcq"] - f["tsu"])


def power(lg: float) -> str:
    e = math.floor(lg)
    m = 10 ** (lg - e)
    if -2 <= e < 4:
        return f"{10 ** lg:,.3g}" if e < 3 else f"{10 ** lg:,.0f}"
    return f"{m:.1f} × 10^{e}" if m < 9.95 else f"1.0 × 10^{e + 1}"


def say(lg: float) -> str:
    """秒数的对数 → 人看得懂的时间。"""
    if lg < 5.4:
        s = 10 ** lg
        return f"{s * 1e6:.0f} 微秒" if s < 1e-3 else f"{s * 1e3:.2g} 毫秒" if s < 0.1 else f"{s:.2g} 秒" if s < 100 else f"{s / 60:.0f} 分钟" if s < 7200 else f"{s / 3600:.0f} 小时"
    y = lg - math.log10(YEAR)
    return f"{10 ** lg / 86400:.0f} 天" if y < 0 else f"{10 ** y:,.0f} 年" if y < 5 else f"{power(y)} 年"


def one(fc: float, fd: float, stages: int, corner: str, n: int) -> None:
    f = FLOP[corner]
    t = 1e6 / fc
    s = settle_of(fc, stages, f)
    hit = f["tw"] * 1e-12 * fc * 1e6 * fd * 1e6
    lg = lg_mtbf(fc, fd, f["tau"], f["tw"], s, n)
    print(f"dfxtp_1，工艺角 {corner}（{SPEED[corner]}）：τ = {f['tau']} ps，T_W = {f['tw']} ps，时钟到输出 {f['tcq']} ps，建立时间 {f['tsu']} ps")
    print(f"时钟 {fc:g} MHz，周期 {t:.0f} ps；信号每秒变 {fd:g} 百万次；{stages} 级同步器" + (f"，共 {n} 个" if n > 1 else ""))
    print(f"  撞进窗口       T_W × f_c × f_d = {f['tw']:g} ps × {fc:g} MHz × {fd:g} MHz = 每秒 {hit:,.0f} 次")
    print(f"  稳定的时间     S = {stages - 1} × ({t:.0f} − {f['tcq']} − {f['tsu']}) = {s:.0f} ps，是 τ 的 {s / f['tau']:.1f} 倍")
    print(f"  还没稳定的比例 e^(−{s / f['tau']:.1f}) = {power(-s / f['tau'] * math.log10(math.e))}")
    print(f"  平均多久一次   MTBF = {power(lg)} 秒 = {say(lg)}")


def table(fd: float) -> None:
    print(f"信号每秒变 {fd:g} 百万次，dfxtp_1，一个同步器平均多久出一次错")
    print("  时钟 MHz    两级，典型 tt      两级，慢 ss      三级，慢 ss")
    for fc in (100, 200, 300, 400, 500, 600):
        cells = [say(lg_mtbf(fc, fd, FLOP[c]["tau"], FLOP[c]["tw"], settle_of(fc, k, FLOP[c]))) for c, k in (("tt", 2), ("ss", 2), ("ss", 3))]
        print(f"  {fc:>7}  " + "".join(" " * max(1, 18 - len(c) - sum(ord(ch) > 0x2E7F for ch in c)) + c for c in cells))


def papers() -> int:
    """两篇文章里的例子：频率、τ、T_W、稳定时间，和文章里写的结果（秒）。"""
    y = YEAR
    rows = [("Ginosar 2011，28 nm，1 GHz / 100 MHz", 1000, 100, 10, 20, 1000, 4e29 * y, "4 × 10^29 年"),
            ("  坏的工艺角，两级，信号每秒变 1000 次", 1000, 0.001, 100, 200, 1000, 60, "约 1 分钟"),
            ("  同上，三级", 1000, 0.001, 100, 200, 2000, y / 12, "约 1 个月"),
            ("  同上，四级", 1000, 0.001, 100, 200, 3000, 1000 * y, "约 1000 年"),
            ("Golson 2014，65 nm，600 MHz / 125 MHz", 600, 125, 44, 350, 1267, 122e3, "122000 秒"),
            ("  时钟减半", 300, 125, 44, 350, 1267 + 1e6 / 600, 6.9e21, "6.9 × 10^21 秒")]
    bad = 0
    for name, fc, fd, tau, tw, s, want, said in rows:
        lg = lg_mtbf(fc, fd, tau, tw, s)
        ok = abs(lg - math.log10(want)) < 0.31             # 文章里只给到数量级，差在两倍以内算对上
        bad += not ok
        print(f"  {'对上了' if ok else '对不上'}  算出 {say(lg)}（{power(lg)} 秒），文章说 {said}：{name.strip()}")
    print("FAIL  mtbf：有对不上的" if bad else "PASS  mtbf：六个例子都对得上")
    return 1 if bad else 0


def main(argv: list[str]) -> int:
    opt = lambda name, default: argv[argv.index(name) + 1] if name in argv else default
    if "-h" in argv or "--help" in argv:
        print(__doc__)
    elif "--papers" in argv:
        return papers()
    elif "--curve" in argv:                                 # 给网页画图用：频率，和四条曲线的 lg(MTBF 秒)
        for fc in range(50, 610, 10):
            print(fc, *(f"{lg_mtbf(fc, 10, FLOP[c]['tau'], FLOP[c]['tw'], settle_of(fc, k, FLOP[c])):.3f}" for c, k in (("tt", 2), ("ss", 2), ("ss", 3), ("ss", 4))))
    elif "--fc" in argv:
        one(float(opt("--fc", 100)), float(opt("--fd", 10)), int(opt("--stages", 2)), opt("--corner", "ss"), int(opt("-n", 1)))
    else:
        table(float(opt("--fd", 10)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

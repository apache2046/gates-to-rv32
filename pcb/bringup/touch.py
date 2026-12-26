"""因为看了一眼，才坏的：在 J7 上夹一只探头，存储器的时钟还合不合格。

    python3 touch.py             两种芯片插在座子里，J7 上什么也不夹，和夹上几样东西
线和驱动器的模型都是 pcb/si 的（那一章的 make sck），这里只在 J7 那只脚上多挂一点电容，别的不动。
"""
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "si"))                                  # 那边也有 show.py：排在前面，用那边的
import line  # noqa: E402
import net  # noqa: E402
import sck  # noqa: E402
from show import answer, rows, table  # noqa: E402

THINGS = [("什么也不夹", 0.0), ("有源探头", 1.0), ("逻辑分析仪的夹子", 5.0), ("×10 探头", 10.0), ("×1 探头，或者一根长线", 100.0)]


def edge(driver, series, pico):
    """PSRAM 的脚上，时钟的沿从 20 % 到 80 % 要几纳秒；J7 上多挂 pico 皮法。"""
    nodes = sck.build(net.sck()[2], driver, series)
    if pico:
        nodes["J7"].append(line.Cap(pico * 1e-12))
    ts, v = line.run(nodes, 30e-9 if pico > 20 else 10e-9)
    return sck.edge(ts, v["U3"]) * 1e9


def limit(driver, series):
    """J7 上最多能挂几皮法，沿还不慢于手册的 1.5 ns。往下取一位小数：四舍五入会把已经过了线的数报成能用。"""
    lo, hi = 0.0, 60.0
    if edge(driver, series, 0.0) > 1.5:
        return 0.0
    while hi - lo > 0.005:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if edge(driver, series, mid) <= 1.5 else (lo, mid)
    return math.floor(lo * 10) / 10


def main():
    fast, slow, chip = rows("drivers.csv")
    who = [("FPGA，R50 = 10 Ω", slow, 10.0), ("自己的芯片，R50 = 0 Ω", chip, 0.0)]
    out = [(name, pf, [edge(d, r, pf) for _, d, r in who]) for name, pf in THINGS]
    most = [limit(d, r) for _, d, r in who]
    if answer({"rows": out, "most": most, "edges": [[edge(d, r, m), edge(d, r, m + 0.1)] for (_, d, r), m in zip(who, most)]}):
        return
    print("  PSRAM 要求时钟的沿（20 – 80 %）不慢于 1.5 ns。下面是几纳秒：")
    table(("J7 上夹着", "pF", *(n for n, _, _ in who)),
          [(n, f"{pf:g}", *(f"{e:.2f}{'' if e <= 1.5 else ' 太慢'}" for e in es)) for n, pf, es in out])
    print("  最多能夹：" + "；".join(f"{n}，{m:.1f} pF" for (n, _, _), m in zip(who, most)))


if __name__ == "__main__":
    main()

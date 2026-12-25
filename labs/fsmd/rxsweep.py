#!/usr/bin/env python3
"""接收器能容忍多大的速率偏差？两份接收器、几种分频，各扫一遍。

    python3 rxsweep.py                 打印每一种情形的可用范围
    python3 rxsweep.py --points 104    打印分频 104 时每一档收错的比例
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

B = Path("build")
DESIGNS = {"直接数时钟": "uart_rx.sv", "16 倍节拍": "alt/uart_rx_16x.sv"}
CASES = [(217, "25 MHz ÷ 115200"), (104, "12 MHz ÷ 115200"), (54, "50 MHz ÷ 921600"), (16, "")]


def sweep(name: str, cpb: int, to: int = 200, step: int = 5) -> list[tuple[int, float]]:
    """返回 [(偏差千分之几, 收错的比例)]"""
    exe = B / f"rx_sweep_{'16x' if '16x' in DESIGNS[name] else 'main'}_{cpb}.vvp"
    subprocess.run(["iverilog", "-g2012", f"-Ptb_rx_sweep.CPB={cpb}", "-s", "tb_rx_sweep", "-o", str(exe), DESIGNS[name], "tb_rx_sweep.sv"], check=True)
    n = 12 if cpb > 200 else 24
    out = subprocess.run(["vvp", "-n", str(exe), "+from=-140", f"+to={to}", f"+step={step}", f"+n={n}"], check=True, capture_output=True, text=True).stdout
    rows = [line.split() for line in out.splitlines() if len(line.split()) == 3 and line.lstrip("-")[0].isdigit()]
    return [(int(e), int(w) / int(k)) for e, w, k in rows]


def window(rows: list[tuple[int, float]]) -> tuple[int, int]:
    """一个都没有收错的那一段（取最长的一段）。"""
    best, cur = (0, -1), []
    for e, bad in rows + [(0, 1.0)]:
        if bad == 0:
            cur.append(e)
        else:
            if len(cur) > best[1] - best[0] + 1 or (cur and best == (0, -1)):
                best = (cur[0], cur[-1])
            cur = []
    return best


def main() -> int:
    B.mkdir(exist_ok=True)
    if sys.argv[1:2] == ["--points"]:
        cpb = int(sys.argv[2])
        with ThreadPoolExecutor(2) as pool:
            got = dict(zip(DESIGNS, pool.map(lambda d: dict(sweep(d, cpb, 80, 10)), DESIGNS)))
        for e in sorted(got["直接数时钟"]):
            print(f"{e / 10:+6.1f} %" + "".join(f"   {got[d][e] * 100:5.1f} %" for d in DESIGNS))
        return 0
    jobs = [(d, c) for c, _ in CASES for d in DESIGNS]
    with ThreadPoolExecutor(4) as pool:
        got = dict(zip(jobs, pool.map(lambda j: window(sweep(*j)), jobs)))
    print("每位周期   直接数时钟            16 倍节拍            （发送方偏慢 … 偏快，一个字节也没有收错的范围）")
    for c, what in CASES:
        cells = "".join(f"   {got[d, c][0] / 10:+5.1f} … {got[d, c][1] / 10:+5.1f} %" for d in DESIGNS)
        print(f"{c:6d}  {cells}    {what}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

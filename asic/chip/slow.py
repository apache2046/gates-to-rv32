"""最慢的两条路，时间花在哪里：一条是出门的，一条在两只触发器之间。读布完线以后的时序报告，把各段加起来。只用标准库。

    python3 slow.py hello            （要先跑完 make hello；小电脑的一份录在 make rec W=computer_slow）

看的是最慢的工艺角：1.08 V、125 °C。起点可以是触发器，也可以是 SRAM 宏：宏读出来要多久，也看得见。
各段加起来要等于一个周期，再加上对面那只触发器的时钟晚到的时间；对不上就报错。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORNER = "nom_slow_1p08V_125C"
LINE = re.compile(r"(-?\d+\.\d+)\s+(-?\d+\.\d+) ([v^]) (\S+) \((\S+)\)\s*$")           # 这一段多久、累计多久、升还是降、引脚、单元
ROWS = ("等时钟沿", "时钟树", "触发器或宏", "门和连线", "IO 单元", "还剩", "对面要提前", "时钟不准")


def newest(design: str, step: str) -> Path:
    runs = sorted((HERE / "build" / design / "run").glob(f"*-{step}"), key=lambda p: int(p.name.split("-")[0]))
    if not runs:
        sys.exit(f"还没有 {design} 的版图：先运行 make chip D={design}。小电脑的一份录在 make rec W=computer_slow")
    return runs[-1]


def number(text: str, what: str) -> float:
    """报告里写着“数 数 说明”的一行，取第一个数。"""
    m = re.search(rf"(-?\d+\.\d+)\s+-?\d+\.\d+\s+{what}", text)
    return float(m[1]) if m else 0.0


def split(path: str) -> dict:
    """把一条路拆成几段。"""
    go, need = path.split("data arrival time", 1)
    start = float(re.search(r"(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+clock \S+ \(rise edge\)", go)[2])
    seg, gates, frm = {**dict.fromkeys(ROWS, 0.0), "等时钟沿": start}, set(), ""
    for t in go.splitlines():
        m = LINE.search(t)
        if not m:
            continue
        d, pin, cell = float(m[1]), m[4], m[5]
        if not frm:
            seg["时钟树"] += d
            frm = pin.rsplit("/", 1)[0] if pin.endswith("CLK") else ""                          # 到了出发的那只触发器，或者 SRAM 宏
        elif pin.rsplit("/", 1)[0] == frm:
            seg["触发器或宏"] += d
            net = re.search(re.escape(t) + r"\n\s+(\S+) \(net\)", go)[1]
        elif "IOPad" in cell and pin.endswith("/pad"):
            seg["IO 单元"] += d
        else:
            seg["门和连线"] += d
            gates.update([pin] if pin.endswith(("/X", "/Y")) else [])
    late = sum(float(m[1]) for m in map(LINE.search, need.splitlines()) if m)                 # 对面那只触发器的时钟树
    period = float(re.search(r"(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+clock \S+ \(rise edge\)", need)[2])
    seg["还剩"] = float(re.findall(r"(-?\d+\.\d+)\s+slack", need)[0])
    seg["对面要提前"] = -number(need, "output external delay") - number(need, "library setup time")
    seg["时钟不准"] = -number(need, "clock uncertainty") - number(need, "clock reconvergence pessimism")
    if abs(sum(seg.values()) - period - late) > 0.002:
        sys.exit(f"各段加起来是 {sum(seg.values()):.3f} ns，应当是 {period + late:.3f}：报告的格式和这里想的不一样")
    return {"from": net, "to": re.search(r"Endpoint: (\S+)", path)[1], "gates": len(gates), "seg": seg, "period": period,
            "mhz": 1000 / (period - seg["还剩"] / (0.5 if start else 1))}                      # 从下降沿出发的，周期缩短 1 ns，它只少 0.5


def paths(design: str) -> list[dict]:
    text = (newest(design, "openroad-stapostpnr") / CORNER / "max.rpt").read_text(encoding="utf-8")
    ps = ["Startpoint:" + p for p in text.split("Startpoint:")[1:]]
    door = next(split(p) for p in ps if "output external delay" in p)
    inside = next(split(p) for p in ps if "library setup time" in p and "input external delay" not in p)
    netlist = (newest(design, "openroad-fillinsertion") / "chip_top.nl.v").read_text(encoding="utf-8")
    inside["to"] = re.search(rf" {re.escape(inside['to'])} \(.*?\.Q\(\\?(\S+?)\s*\)", netlist, re.S)[1]
    return [door, inside]


def main(design: str) -> int:
    ps = paths(design)
    short = lambda s: ".".join(s.split(".")[-2:])                                             # noqa: E731  名字只留最后两段
    print(f"最慢的工艺角（1.08 V，125 °C），一个周期 {ps[0]['period']:g} ns。各段多少 ns：")
    print(f"{'':<14}{'出门最紧的一条':<17}门里最慢的一条")
    for zh, k in (("从", "from"), ("到", "to")):
        print(f"  {zh:<13}{short(ps[0][k]):<24}{short(ps[1][k])}")
    for r in ROWS:
        a, b = (f"{p['seg'][r]:6.2f}" + (f"（{p['gates']} 个门）" if r == "门和连线" else "") for p in ps)
        print(f"  {r}{' ' * (14 - 2 * len(r) + sum(c < '一' for c in r))}{a}{' ' * (24 - len(a) - sum(c >= '一' or c in '（）' for c in a))}{b}")
    print(f"  {'最快能跑':<10}{ps[0]['mhz']:6.1f} MHz              {ps[1]['mhz']:6.1f} MHz")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))

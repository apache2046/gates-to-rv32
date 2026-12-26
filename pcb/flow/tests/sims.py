#!/usr/bin/env python3
"""整块板的仿真：好板必须 PASS，焊错的板必须 FAIL。不需要 KiCad。

接反两个灯、漏焊一个电阻：ERC 和 DRC 都一句话也不说，只有仿真知道这块板该做什么。
"""
import sys
from pathlib import Path

FLOW = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(FLOW))
import own_parts  # noqa: E402
import sim  # noqa: E402
from lib import board  # noqa: E402

WRONG = [                                              # 名字，怎么弄坏
    ("第二、第三个灯接反", {"swap": [("U2.12", "U2.13")]}),
    ("清零键少焊了上拉电阻 R3", {"without": ["R3"]}),
    ("计数按键少焊了上拉电阻 R1", {"without": ["R1"]}),
    ("第一个灯焊反了", {"swap": [("D1.1", "D1.2")]}),
    ("计数器的使能和地接反", {"swap": [("U2.7", "U2.8")]}),
]


def last(text: str) -> str:
    """输出里说 PASS 或 FAIL 的那一句。"""
    lines = [t for t in text.split("\n") if "PASS" in t or "FAIL" in t] or text.split("\n")
    return lines[-1][max(lines[-1].find("PASS"), lines[-1].find("FAIL"), 0):]


def main() -> int:
    bad = 0
    out = FLOW / "build" / "passive.vvp"
    out.parent.mkdir(exist_ok=True)
    rc, text = sim.tool("iverilog", "-g2012", "-Wall", "-s", "tb_passive", "-o", out,
                        FLOW / "tests" / "passive.sv", FLOW / "models" / "passive.sv")
    if rc == 0:
        rc, text = sim.tool("vvp", "-n", out)
    print(text)
    bad += rc != 0
    b = board.load("count4")
    rc, text = sim.simulate(b)
    print(last(text))
    bad += rc != 0
    for name, how in WRONG:
        rc, text = sim.simulate(b, folder="bad", **how)
        caught = rc != 0 and "FAIL" in text
        bad += not caught
        print(f"  {'抓住了' if caught else '漏掉了'}  {name}：{last(text)}")
    stale = [f.name for f, t in own_parts.files().items()
             if not f.exists() or f.read_text(encoding="utf-8") != t]
    bad += bool(stale)
    print(f"{'FAIL' if stale else 'PASS'}  library/ 和 own_parts.py 写的一样"
          + "".join(f"；要重做 {t}" for t in stale))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""两份波形从头比到尾，找出第一处不同。手里有一份好的版本、另一份改坏了的时候最有用。

    python3 wavediff.py build/mulsys_good.vcd build/mulsys.vcd [时钟名，默认 clk]

每个时钟上升沿之前看一眼：设计里面、两份都有的信号，好的那份有确定的值，另一份却不一样，就是一处不同。
测试台自己的变量不比。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "book"))
from wave import Vcd  # noqa: E402


def show(v: str) -> str:
    return format(int(v, 2), "x") if set(v) <= {"0", "1"} else "x"


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    good, bad = Vcd(sys.argv[1]), Vcd(sys.argv[2])
    clk = sys.argv[3] if len(sys.argv) > 3 else "clk"
    pairs = {}                                              # 同一根线在每一层都有名字，只留最里面的那个
    for name, sig in good.sigs.items():
        if name.count(".") >= 2 and name in bad.sigs and bad.sigs[name].width == sig.width:
            old = pairs.get(id(sig))
            if old is None or name.count(".") > old.count("."):
                pairs[id(sig)] = name
    ns = good.tick_fs / 1e6                                 # 一个刻度是多少 ns
    edges = good.edges(clk, 1, min(good.end, bad.end))
    for k, t in enumerate(edges):
        hits = []
        for name in pairs.values():
            g, b = good.sigs[name].at(t - 1), bad.sigs[name].at(t - 1)
            if set(g) <= {"0", "1"} and g != b:
                hits.append((name, g, b))
        if hits:
            print(f"前 {k} 个时钟沿完全一样。{t * ns:.0f} ns 的时钟沿到来时，第一次出现不同：")
            for name, g, b in hits:
                print(f"  {name:<34} 好的 {show(g):>8}   坏的 {show(b):>8}")
            return 0
    print(f"{len(edges)} 个时钟沿、{len(pairs)} 个信号，完全一样")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""第一份手工网表：32 位的二选一，y = s ? !b : !a。

    python3 first.py build          搭出来，查功能，算面积和延迟
    python3 first.py tool           工具从一行 RTL 综合出来的同一个电路，十二种常见的配方里最小的
    python3 first.py asked          还是那一行 RTL，换一种照式子映射的配方
    python3 first.py named          回到常见的配方，RTL 里只点名一只反相器
    python3 first.py broken         故意接错一根线，看检查和证明各说什么
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import cellnet  # noqa: E402
import judge  # noqa: E402
import recipes  # noqa: E402
import rival  # noqa: E402
import tune  # noqa: E402

RTL = "asic/hand/gate/rtl/busmux.sv"
N = 32


def busmux(wrong: bool = False) -> dict:
    n = cellnet.Net("busmux", a=("input", N), b=("input", N),
                    s=("input", 1), y=("output", N))
    # 选择信号的两种极性，32 位共用；反相器要推 32 个门，所以用大号
    hi, lo = n.s[0], n.inv_8(n.s[0], name="lo")
    for i in range(N):
        n.y[i] = n.o22ai_1(n.a[i], hi, n.b[i], lo, name=f"bit{i}")  # !((a+s)·(b+!s))
    if wrong:
        n.cells["bit7"]["connections"]["B1"] = [n.b[8]]
    return n.module()


def sized(nets: list) -> dict:
    """最小的几份都调大小号，直到和手工的一样快，再取最小的。"""
    goal = judge.timing(busmux()) + 1
    small = sorted(nets, key=cellnet.area)[:6]
    rows = [r for m in small for r in tune.tune(m, [goal], moves=400_000)]
    return min(rows, key=lambda r: r["area"])["net"] if rows else small[0]


def answer(v: dict) -> dict:
    return {"y": ~(v["b"] if v["s"] else v["a"])}


def report(m: dict, what: str) -> None:
    print(f"{what}：{len(m['cells'])} 个单元，{cellnet.area(m):.0f} µm²，{judge.timing(m):.0f} ps")
    print("  " + "，".join(f"{k} × {v}" for k, v in cellnet.count(m).items()))
    bad = judge.check(m, answer)
    print("  两万组随机输入，" + ("全对" if bad is None else "有错：" + bad))
    ok, say = judge.prove(m, RTL, "busmux")
    print("  和 RTL 比：" + say)
    if bad or not ok:
        sys.exit(1)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) == 2 else ""
    if what in ("build", "broken"):
        report(busmux(what == "broken"), "手工搭的")
    elif what in ("tool", "named"):
        src = RTL if what == "tool" else RTL.replace(".sv", "_inv.sv")
        nets = [rival.synth("busmux", src, "busmux", "", r, t) for r in recipes.USUAL for t in (400, 1000, 100_000)]
        report(sized(nets), f"工具（{len(recipes.USUAL)} 种常见的配方里最小的一份）")
    elif what == "asked":
        print("交给 ABC 的命令：" + recipes.commands("C9"))
        report(sized([rival.synth("busmux", RTL, "busmux", "", "C9", 1000)]), "工具")
    else:
        sys.exit(__doc__)

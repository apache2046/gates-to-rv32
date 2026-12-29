"""读者自己写的电路：ex/ 和 sol/ 里的 build(n)，装成网表。compare.py 和 judge_ex.py 都从这里拿。"""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
from cellnet import Net  # noqa: E402

PORTS = {
    "eq32": dict(a=("input", 32), b=("input", 32), eq=("output", 1)),
    "lt32": dict(a=("input", 32), b=("input", 32), lt=("output", 1)),
    "myadd": dict(a=("input", 32), b=("input", 32), s=("output", 33)),
}
TOP = {"myadd": "add32"}


def load(name: str, folder: str) -> dict:
    """运行 folder/name.py 的 build，返回网表。没有接的输出、多接的脚，cellnet 会用中文说清是哪一个。"""
    f = runpy.run_path(str(HERE / folder / f"{name}.py"))
    n = Net(TOP.get(name, name), **PORTS[name])
    f["build"](n)
    n.drop_unused()
    return n.module()


def mul8(folder: str) -> dict:
    """8 × 8 位无符号乘法器：部分积和最后的行波加法是现成的，压缩树用 folder/mul8.py 的 compress。"""
    n = Net("mul8", a=("input", 8), b=("input", 8), p=("output", 16))
    col: list[list] = [[] for _ in range(16)]
    for i in range(8):
        for j in range(8):
            col[i + j].append((150 + 5 * i, n.and2_0(n.a[i], n.b[j], name=f"pp{i}_{j}")))
    runpy.run_path(str(HERE / folder / "mul8.py"))["compress"](n, col)
    if any(len(c) > 2 for c in col):
        raise ValueError(f"第 {next(i for i, c in enumerate(col) if len(c) > 2)} 列还剩不止两位")
    carry = None
    for i, c in enumerate(col):
        bits = [w for _, w in c] + ([carry] if carry is not None else [])
        carry = None
        if not bits:
            n.p[i] = "0"
        elif len(bits) == 1:
            n.p[i] = bits[0]
        elif len(bits) == 2:
            carry, n.p[i] = n.ha_1(*bits, name=f"last{i}")
        else:
            carry, n.p[i] = n.fa_1(*bits, name=f"last{i}")
    n.drop_unused()
    return n.module()

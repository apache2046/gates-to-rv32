"""rtl/alu_lean.sv：手工 ALU 的想法写成普通 RTL，一个单元也不点名。综合出来多大，和课程的 ALU 等不等价，装进处理器对不对。

    python3 lean.py            三种进位树，几种照式子映射的配方，三块分开综合；操作码早到 1.1 ns，和 compare.py 的 alu_core 一样
    python3 lean.py test       顶替处理器里的 ALU，跑官方指令测试和随机程序
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import bench as B  # noqa: E402
import cellnet as C  # noqa: E402
import compare as K  # noqa: E402
import incore  # noqa: E402
import judge as J  # noqa: E402
import rival as R  # noqa: E402
import tune as T  # noqa: E402

TREES = ("Sklansky", "Kogge-Stone", "Brent-Kung")
RECIPES = ("keep", "K3", "K5", "K7", "N3", "C9")                  # 加法器那一块；译码用 C9，移位器用 K5
AT = (1600, 2000, 2500, 4000)


def _one(a) -> tuple:
    os.nice(10)
    tree, r = a
    m = R.synth("lean", K.LEAN, "alu", "", f"C9/K5/{r}", 1500, params={"TREE": str(tree)}, blocks=("alu_ctl", "lean_shift", "*lean_arith*"))
    return tree, r, T.tune(m, list(AT), moves=600_000, arrive=K.op_early(m))


def main() -> None:
    low: dict = {}
    for tree, r, rows in B.work(_one, [(t, r) for t in range(3) for r in RECIPES]):
        for x in rows:
            if (tree, x["target"]) not in low or x["area"] < low[tree, x["target"]]["area"]:
                low[tree, x["target"]] = {**x, "recipe": r}
    print(f"alu_lean.sv，三块分开综合，面积 µm²\n{'不超过 ps':<16}" + "".join(f"{x:>8}" for x in AT))
    for t, name in enumerate(TREES):
        print(f"{'TREE=' + str(t) + ' ' + name:<20}" + "".join(f"{low[t, x]['area']:>8.0f}" if (t, x) in low else f"{'—':>8}" for x in AT))
    best = min((low[t, AT[0]] for t in range(3) if (t, AT[0]) in low), key=lambda r: r["area"])
    ok, say = J.prove(best["net"], K.rtl_of(K.BLOCKS["alu_core"]), "alu")
    print(f"{AT[0]} ps 最小的那一份，和课程的 ALU 比：{say}")
    C.write(best["net"], HERE / "build" / "alu_lean.v")
    sys.exit(not ok)


def test() -> None:
    incore.BUILD.mkdir(parents=True, exist_ok=True)
    f = incore.BUILD / "alu__lean.sv"
    f.write_text("\n".join((C.ROOT / x).read_text(encoding="utf-8") for x in K.LEAN[1:]), encoding="utf-8")
    incore.run_tests(f)


if __name__ == "__main__":
    if sys.argv[1:] in ([], ["test"]):
        (test if sys.argv[1:] else main)()
    else:
        sys.exit(__doc__)

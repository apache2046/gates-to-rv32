"""试过，用处很小的，或者一开始输掉的。每一条都重新搭出来、查过功能、调过大小号，再和后来用的比。

    python3 tries.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import adders as A  # noqa: E402
import alu_hand as H  # noqa: E402
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
import mine  # noqa: E402
import pieces as Q  # noqa: E402
import prefix as P  # noqa: E402
import search as S  # noqa: E402
import tune as T  # noqa: E402


def line(name: str, m: dict, spec, at: list[int], **k) -> None:
    bad = J.check(m, spec, n=1500)
    if bad:
        sys.exit(f"FAIL  {name}：{bad}")
    got = {r["target"]: r["area"] for r in T.tune(m, at, moves=700_000, **k)}
    pad = " " * (34 - sum(2 if ord(x) > 0x2e80 else 1 for x in name))
    print(f"  {name}{pad}" + "".join(f"{t:>8} ps " + (f"{got[t]:>5.0f} µm²" if t in got else "做不到   ") for t in at), flush=True)


print("小于：第一级门吃一位还是两位")
less = lambda v: {"lt": int(v["a"] < v["b"])}  # noqa: E731
line("每位先算 g、p", Q.lt_by_bits(), less, [700, 1500])
line("一口气吃两位", mine.load("lt32", "sol"), less, [700, 1500])

print("移位器：最后 32 只反相器，单独放还是并进最后一排")
line("单独放", Q.shift32((0, 1, 2, 3, 4)), Q.shift_spec, [1200, 2000])
line("并进去，o22ai 换成 o22a", Q.shift32((0, 1, 2, 3, 4), merge=True), Q.shift_spec, [1200, 2000])

print("移位器：先移 16 位还是先移 1 位")
line("大步在前", Q.shift32(merge=True), Q.shift_spec, [1200, 2000])
line("小步在前", Q.shift32((0, 1, 2, 3, 4), merge=True), Q.shift_spec, [1200, 2000])

print("加法器：层数少的树是不是更好")
add = lambda v: {"s": v["a"] + v["b"]}  # noqa: E731
found = min((HERE / "nets/found").glob("adder_*.v"), key=lambda f: abs(int(f.stem[6:]) - 1100))
line(f"Kogge-Stone，{P.depth(P.named('ks', 32), 32)} 层", A.tree(P.named("ks", 32)), add, [1100, 2000])
line(f"Sklansky，{P.depth(P.named('sklansky', 32), 32)} 层", A.tree(P.named("sklansky", 32)), add, [1100, 2000])
nodes = S.unpack(json.loads((HERE / "data/found_adder.json").read_text(encoding="utf-8"))[found.stem[6:]])["nodes"]
line(f"搜出来的，{P.depth(nodes, 32)} 层", C.read(found, "add32"), add, [1100, 2000])

print("加法器：反相门后面的反相器，合成一个同相的单元还是分开")
line("Han-Carlson，合并", A.tree(P.named("hc", 32)), add, [1000, 2000])
line("Han-Carlson，分开", A.tree(P.named("hc", 32), merge=False), add, [1000, 2000])

print("ALU：译码也做成最快的")
early = lambda m: {b: -1100.0 for b in m["ports"]["op"]["bits"]}  # noqa: E731
for fast in (False, True):
    m = H.alu(P.named("sk2", 32), ctl=H.control(fast))
    line("快的译码" if fast else "小的译码", m, H.spec, [1500, 2000], arrive=early(m))

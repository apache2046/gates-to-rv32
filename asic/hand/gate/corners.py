"""大小号是在典型角 tt 调的。换到慢角 ss（100 °C，1.60 V）和快角 ff（−40 °C，1.95 V），几方的快慢次序会不会变？
再把每一方都改成按慢角来调大小号，同样快的时候谁小。

操作码比操作数早到 1.1 ns，这是典型角的数。换了角，前面的电路也跟着变慢、变快，所以早到的时间也要放大、缩小（SCALE）。

    python3 corners.py              ALU，各方在 1.6 ns 和 2.5 ns 的赢家（工具的几方要先在这台机器上跑过 compare.py alu_core）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import cellnet as C  # noqa: E402
import compare as K  # noqa: E402
import tune as T  # noqa: E402

SCALE = {"tt": 1.0, "ss": 2.0, "ff": 0.63}               # 这一章 142 份网表，所有输入同时到，换了角以后延迟变成几倍：中位数 1.97 和 0.63


def early(m: dict, corner: str) -> dict:
    return {b: SCALE[corner] * x for b, x in K.op_early(m).items()}


if __name__ == "__main__":
    sides = list(dict.fromkeys(r["side"] for r in json.loads((HERE / "data/alu_core.json").read_text(encoding="utf-8"))["rows"]))
    pad = lambda x, n: x + " " * (n - sum(2 if ord(c) > 0x2e80 else 1 for c in x))  # noqa: E731
    print(f"{pad('延迟 ps', 24)}  面积 µm²      tt      ss      ff   ss / tt")
    for at in (1600, 2500):
        for k, s in enumerate(sides):
            f = HERE / "nets" / f"alu_core_hand_{at}.v" if s == "手工" else HERE / "build/best" / f"alu_core_tool{k}_{at}.v"
            if f.exists():
                m = C.read(f, "alu")
                d = [T.start(m, corner=c, arrive=early(m, c))[0] for c in ("tt", "ss", "ff")]
                print(f"{pad(s, 24)}{C.area(m):>10.0f}" + "".join(f"{x:>8.0f}" for x in d) + f"{d[1] / d[0]:>10.2f}")

    at = (3600, 4000, 5000, 6000)
    print("\n按慢角调大小号，面积 µm²\n" + pad("延迟不超过 ps", 24) + "".join(f"{x:>10}" for x in at))
    for k, s in enumerate(sides):
        best = {}
        for f in [HERE / "nets" / f"alu_core_hand_{x}.v" if s == "手工" else HERE / "build/best" / f"alu_core_tool{k}_{x}.v" for x in (1400, 1500, 1600, 1800, 2500)]:
            if f.exists():
                m = C.read(f, "alu")
                for r in T.tune(m, list(at), moves=1_000_000, corner="ss", arrive=early(m, "ss")):
                    best[r["target"]] = min(best.get(r["target"], 1e9), r["area"])
        if best:
            print(pad(s, 24) + "".join(f"{best[x]:>10.0f}" if x in best else f"{'—':>10}" for x in at), flush=True)

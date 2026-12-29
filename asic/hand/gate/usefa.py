"""32 × 32 位乘法器，从一行 x * y 到手工，每次只改一处：换一条命令、用映射文件、多余的换回来、换结构、点名、全部手工。

    python3 usefa.py

映射文件的做法写在 rival.py 的 synth 里：
    maps/fa.v        Yosys 压缩加数时，一位用一个 fa_1
    maps/fa_back.v   有一个输入是常数、或者两个输入相同的 fa_1，换回式子再化简，来回六遍。少了这一步，32 位的 Booth 乘法器要多用一倍的全加器
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import bench as B  # noqa: E402
import cellnet as C  # noqa: E402
import compare as K  # noqa: E402
import judge as J  # noqa: E402
import recipes  # noqa: E402
import rival as R  # noqa: E402
import torl  # noqa: E402
import tune as T  # noqa: E402

EMAP, PLAIN = ("E1", "E2", "E5"), ("K5", "K9", "C9", "MB")
pad = lambda x, n: x + " " * (n - sum(2 if ord(c) > 0x2e80 else 1 for c in x))  # noqa: E731


def _synth(a):
    os.nice(10)
    k, src, front, r, t = a
    return k, R.synth("mul", src, "mul32", front, r, t)


def adders(m: dict) -> int:
    return sum("__fa_" in c["type"] for c in m["cells"].values())


def main(at: int = 8000) -> None:
    """每一步都调到同样快再比：图小的映射很慢，不调就比，看不出谁好。"""
    best = next(r for r in json.loads((K.DATA / "mul.json").read_text(encoding="utf-8"))["rows"] if r["side"] == "手工" and r["target"] == at)
    hand = K.mul_hands()[best["how"]]
    write = lambda name, keep: os.path.relpath(torl.write(hand, "mul32", HERE / "build/rtl" / f"mul32_{name}.sv", keep), C.ROOT)  # noqa: E731
    rtl, plain, named = "asic/hand/gate/rtl/mul32.sv", write("steps0", ()), write("steps1", ("fa", "ha"))
    steps = [("一行 x * y，常见的配方", rtl, ("", "booth"), recipes.USUAL), ("换一条命令：emap -a", rtl, ("", "booth"), EMAP),
             ("全加器的映射文件", rtl, ("fa+raw", "booth+fa+raw"), PLAIN), ("同上，多余的换回来", rtl, ("fa", "booth+fa"), PLAIN),
             ("手工的结构，写成式子", plain, ("",), (*PLAIN, *EMAP)), ("同上，只点名全加器", named, ("",), PLAIN), ("手工", None, (), ())]
    jobs = [(k, src, f, r, t) for k, (_, src, fronts, rs) in enumerate(steps) for f in fronts for r in rs for t in ((1000,) if r in R.NO_TARGET else (6000, 100_000))]
    nets = {k: [] for k in range(len(steps))}
    for k, m in B.work(_synth, jobs):
        nets[k].append(m)
    nets[len(steps) - 1].append(hand)
    print(f"32 × 32 位乘法器，都调过大小号，{at} ps 以内最小的一份\n{pad('', 28)}  面积 µm²   延迟 ps   全加器")
    for k, (name, *_) in enumerate(steps):
        got = [r for m in sorted(nets[k], key=C.area)[:4] for r in T.tune(m, [at], moves=1_500_000)]
        r = min(got, key=lambda r: r["area"])
        if J.check(r["net"], K.BLOCKS["mul"]["spec"], n=1000):
            sys.exit(f"FAIL  {name}：算错了")
        print(f"{pad(name, 28)}{r['area']:>10.0f}{r['delay']:>10.0f}{adders(r['net']):>9}", flush=True)


if __name__ == "__main__":
    main() if len(sys.argv) == 1 else sys.exit(__doc__)

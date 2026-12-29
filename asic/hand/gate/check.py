"""make check 的内容：录下来的成绩重新量一遍，网表重新证明一遍，故意弄坏的必须被发现。"""
from __future__ import annotations

import copy
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import adders as A  # noqa: E402
import cellnet as C  # noqa: E402
import compare as K  # noqa: E402
import first  # noqa: E402
import judge as J  # noqa: E402
import layout  # noqa: E402
import power as W  # noqa: E402
import trace  # noqa: E402

bad = 0


def say(ok: bool, text: str) -> None:
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {text}", flush=True)


# 第一份网表
right, wrong = first.busmux(), first.busmux(True)
say(J.check(right, first.answer) is None and J.prove(right, first.RTL, "busmux")[0], "二选一：随机输入和证明都通过")
say(J.check(wrong, first.answer) is not None and not J.prove(wrong, first.RTL, "busmux")[0], "二选一：接错一根线，随机输入和证明都发现")

# data/ 里的每个数，都从 nets/ 里的网表重新量出来
for block, b in K.BLOCKS.items():
    f = HERE / "data" / f"{block}.json"
    if not f.exists():
        say(False, f"{block}：没有 data/{block}.json")
        continue
    rows = [r for r in json.loads(f.read_text(encoding="utf-8"))["rows"] if r["side"] == "手工"]
    worst, wrong_f, proved, seen = 0.0, 0, 0, set()
    for r in rows:
        m = C.read(HERE / "nets" / f"{block}_hand_{r['target']:.0f}.v", b["top"])
        worst = max(worst, abs(C.area(m) - r["area"]))
        early = {"arrive": b["arrive"](m)} if "arrive" in b else {}
        if not early:
            worst = max(worst, abs(J.timing(m) - r["delay"]) - 1.0)                    # 网表写成文件再读回来，次序变了，延迟最多差到第四位
        key = (round(C.area(m), 2), round(r["delay"], 1))
        if key in seen:
            continue
        seen.add(key)
        wrong_f += bool(C.faults(m)) or J.check(m, b["spec"], n=2000) is not None
        proved += K.mul_proof(r["how"], m) is None if block == "mul" else J.prove(m, K.rtl_of(b), b["top"])[0]
    n = len(seen)
    say(worst < 0.01 and not wrong_f and proved == n, f"{block}：{len(rows)} 行成绩和网表对得上，{n} 份不同的网表，证明了 {proved} 份")

# 功耗的仿真器：稳定下来的值和不带延迟算的处处一样；没有毛刺的那份功耗不会更大
m = A.ripple(32, "gates")
import random  # noqa: E402
r = random.Random(1)
p = W.power(m, [{"a": r.getrandbits(32), "b": r.getrandbits(32)} for _ in range(150)])
say(p["calm"] < p["power"] and 0 < p["extra"] < 0.9 and p["settle_ps"] <= J.timing(m) + 1, f"带延迟的仿真：最晚 {p['settle_ps']:.0f} ps 稳定，不晚于时序分析的 {J.timing(m):.0f} ps；毛刺占翻转的 {100 * p['extra']:.0f}%")
say(len(trace.vectors()) > 2000, f"处理器里录下来的操作数：{len(trace.vectors())} 个周期")

# 乘法器：两种都能证明，八处故意的错误都能发现
t = subprocess.run([sys.executable, "-B", str(HERE / "algebra.py")], capture_output=True, text=True)
say(t.returncode == 0 and len(re.findall("发现了", t.stdout)) == 8 and t.stdout.count("PASS") == 2, "乘法器：两种都证明了，八处故意的错误都发现了")

# 版图：做过签核的，就是表里每一方最小的那一份
for b in layout.PLAN:
    sign = json.loads((HERE / f"data/sign_{b}.json").read_text(encoding="utf-8"))
    least = {s: min(f, key=lambda r: r["core"])["name"] for s, f in layout.clean(b)[1].items() if f}
    say(least == {s: q["name"] for s, q in sign.items()} and all(q["drc"] == 0 and q["lvs"] and q["same"] for q in sign.values()), f"{b} 的版图：{len(sign)} 方最小的一份都签核过")

# 处理器的测试也要抓得住接错线的 ALU（没有装 RISC-V 编译器时，测试程序用现成的）
w = copy.deepcopy(C.read(HERE / "nets/alu_core_hand_1600.v", "alu"))
same = [i for i, c in w["cells"].items() if C.INFO[c["type"]]["short"].startswith("nand3")]
y = w["ports"]["y"]["bits"][5]
two = {**w, "cells": {**w["cells"], "extra": {"type": "sky130_fd_sc_hd__buf_2", "connections": {"A": [y], "X": [y]}}}}
say(not C.faults(w) and len(C.faults(two)) == 1, "ALU：每根线只有一个门在推；多接一只缓冲器，和别的门推同一根线，查得出来")
a, b = (w["cells"][same[k]]["connections"] for k in (len(same) // 4, len(same) // 2))
a["A"], b["A"] = b["A"], a["A"]
say(not J.prove(w, K.rtl_of(K.BLOCKS["alu_core"]), "alu")[0], "ALU：两个门的输入对调，证明不通过")

t = subprocess.run([sys.executable, "-B", str(HERE / "runs.py"), "check"], capture_output=True, text=True)
print(t.stdout, end="")
say(t.returncode == 0, "录下来的运行没有过期")
sys.exit(bool(bad))

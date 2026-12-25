#!/usr/bin/env python3
"""输入不动的时候，一个单元漏多少电。

    python3 leak.py states inv_1 nand2_1 nor2_1      每种输入状态的漏电功耗，和 .lib 里的 leakage_power 对照（make leak）
    python3 leak.py temp                             inv_1 的漏电随温度变化，三个工艺角（make leak-temp）
    python3 leak.py gmin                             默认的 gmin 会给出怎样的假漏电（make leak-gmin）
    python3 leak.py path                             漏电走的是哪条路：沟道，还是 N 阱（make leak-path）

漏电只有皮安（1e-12 A）量级，而 ngspice 为了好解方程，默认在每个 PN 结旁边并一个 1e12 欧的电阻（gmin = 1e-12 S），
1.8 V 加上去就是 1.8 pA，和要量的东西一样大。所以这里把 gmin 调小到 1e-15，电流的误差限也跟着收紧。
"""
from __future__ import annotations

import itertools
import json
import re
import sys

from char import ports
from spicelib import LIB, attr, deck, groups, lib_cell, run

TINY = "option gmin=1e-15 abstol=1e-16 reltol=1e-4"


def inputs(cell: str) -> list[str]:
    return sorted(p for p in ports(cell) if p not in ("VNB", "VPB", "VPWR", "VGND", "Y", "X"))


def states(cell: str, corner: str = "tt", temp: float = 25, vdd: float = 1.8, gmin: str = TINY) -> dict[str, float]:
    """{输入状态: 漏电功耗 nW}；状态写成 "01" 这样，次序是 A、B、C、D。"""
    pins = inputs(cell)
    combos = ["".join(c) for c in itertools.product("01", repeat=len(pins))]
    net = {"VNB": "0", "VGND": "0", "VPB": "vdd", "VPWR": "vdd", "Y": "y", "X": "y"}
    lines = [f"x1 {' '.join(net.get(p, p.lower()) for p in ports(cell))} {LIB}{cell}"] + [f"v{p.lower()} {p.lower()} 0 0" for p in pins]
    ctl = [gmin]
    for c in combos:
        ctl += [f"alter v{p.lower()} dc = {vdd if b == '1' else 0}" for p, b in zip(pins, c)]
        # 电源给出的电流，加上输入脚流进去的（接 1 的输入也接在电源上）
        ctl += ["op", f"let p = -{vdd} * (i(vdd)" + "".join(f" + i(v{p.lower()})" for p, b in zip(pins, c) if b == "1") + ") * 1e9", 'echo "ROW $&p"']
    rows = run(deck(*lines, control=ctl, corner=corner, temp=temp, vdd=vdd, title=f"{cell} 的漏电"), f"leak_{cell}_{corner}_{temp:g}").rows("ROW")
    return dict(zip(combos, (r[0] for r in rows)))


def library(cell: str, corner: str = "tt") -> dict[str, float]:
    """.lib 里每个 leakage_power 组的 value 和 when，换成同样的状态写法。"""
    pins, out = inputs(cell), {}
    for g in groups(lib_cell(cell, corner), "leakage_power"):
        lit = {n: "0" if bang else "1" for bang, n in re.findall(r"(!?)(\w+)", attr(g, "when"))}
        out["".join(lit[p] for p in pins)] = float(attr(g, "value"))
    return out


def path(cell: str, state: str) -> tuple[float, float]:
    """电源脚 VPWR 和 N 阱 VPB 各接一个电源，分开量（pW）。"""
    pins = dict(zip(inputs(cell), state))
    net = {"VNB": "0", "VGND": "0", "VPB": "well", "VPWR": "p", "Y": "y"}
    r = run(deck("vw well 0 1.8", "vp p 0 1.8", "vh hi 0 1.8", f"x1 {' '.join(net.get(n) or ('hi' if pins[n] == '1' else '0') for n in ports(cell))} {LIB}{cell}",
                 control=[TINY, "op", "let a = -1.8e12 * i(vp)", "let b = -1.8e12 * i(vw)", 'echo "ROW $&a $&b"'], supply=False, title=f"{cell} 的漏电走哪条路"), "leak_path")
    return tuple(r.rows("ROW")[0])


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    mode, rest = argv[0], [a for a in argv[1:] if not a.startswith("--")]
    if mode == "states":
        data = {}
        for cell in rest or ["inv_1", "nand2_1", "nor2_1"]:
            ours, ref = states(cell), library(cell)
            data[cell] = {"pins": inputs(cell), "spice": ours, "lib": ref}
            if "--json" not in argv:
                print(f"{cell}（输入 {'、'.join(inputs(cell))}），1.8 V，25 °C")
                for s in ours:
                    print(f"  {s}　仿真 {1000 * ours[s]:7.3f} pW　库里 {1000 * ref[s]:7.3f} pW")
        if "--json" in argv:
            print(json.dumps(data))
    elif mode == "temp":
        temps, rows = [-40, -20, 0, 25, 50, 75, 100, 125], {}
        for corner in ("tt", "ss", "ff"):
            rows[corner] = [[s["0"], s["1"]] for s in (states("inv_1", corner, t) for t in temps)]
        if "--json" in argv:
            print(json.dumps({"temps": temps, "rows": rows}))
        else:
            print("inv_1 的漏电功耗（pW，两种输入状态的平均），电源 1.8 V")
            print("  温度 °C " + "".join(f"{t:>10}" for t in temps))
            for c, r in rows.items():
                print(f"  {c:<8}" + "".join(f"{500 * (a + b):>10.{0 if a + b > 0.2 else 1 if a + b > 0.02 else 2}f}" for a, b in r))
    elif mode == "path":
        print("输出都是 0，P 管都关着。漏电从哪里流出来（pW）")
        for cell, s, zh in (("inv_1", "1", "一只 P 管"), ("nor2_1", "11", "两只 P 管串联，都关着")):
            a, b = path(cell, s)
            print(f"  {cell} 输入 {s}（{zh}）　穿过沟道 {a:.2f}　从 N 阱流进漏极 {b:.2f}")
    elif mode == "gmin":
        for name, g in (("默认 gmin = 1e-12", "option gmin=1e-12"), ("gmin = 1e-15", TINY)):
            r = states("inv_1", gmin=g)
            print(f"{name}：输入 0 时 {1000 * r['0']:.2f} pW，输入 1 时 {1000 * r['1']:.2f} pW")
        r = library("inv_1")
        print(f"库里：　　　　　　输入 0 时 {1000 * r['0']:.2f} pW，输入 1 时 {1000 * r['1']:.2f} pW")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

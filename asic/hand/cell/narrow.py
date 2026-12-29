#!/usr/bin/env python3
"""把窄一格的四种门加进库里，让综合工具自己决定用不用。同一份 RTL、同一个配方，各综合两次，只差这四个单元。

    python3 narrow.py [设计 …]           不写就是一整张表；设计的名字见 asic/designs.txt，另有 mul16、regfile_hot
    python3 narrow.py --prove [设计 …]   另外证明两份网表都和 RTL 是同一个电路

每个设计用课程自己的两种配方（area 图省面积，speed 图快），目标延迟从很紧到很松，一共九种设置，两边各取最好的。没有算连线。
ABC 每次挑单元都带点运气，同一个设计换个目标就差百分之一两，所以只跑一次比不出这么小的差别。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import own
import cellnet as C
import judge as J
import asic
import cells
import pdks

ROOT = own.HERE.parents[2]
OURS = [f"hand__{n}" for n in cells.GATES]
EXTRA = {"decoder": asic.Design("decoder", "decoder", ["cpu/common/alu_pkg.sv", "cpu/common/rv_pkg.sv", "cpu/common/decoder.sv"], [], ""),
         "mul16": asic.Design("mul16", "mul16", ["asic/hand/place/rtl/mul16.sv"], [], ""),
         "regfile_hot": asic.Design("regfile_hot", "rf_low", ["asic/hand/place/rtl/rf_low.sv"], ["ONEHOT=1"], "")}
SETTINGS = [("area", t) for t in (1000, 3000, 10000, 100000)] + [("speed", t) for t in (700, 1000, 2000, 4000, 100000)]
DEFAULT = ["alu", "decoder", "mul16", "regfile_hot", "core_trap"]


def library() -> Path:
    """库的 .lib 只加这四个门（不加存储单元和全加器：综合工具不会用，还可能弄错）。"""
    full, out = C.LIB["tt"].read_text(encoding="utf-8"), own.MERGED / "gates_tt.lib"
    k = full.index('    cell ("hand__')
    mine = [m[0] for m in re.finditer(r'^    cell \("(hand__\w+)"\) \{.*?^    \}\n', full[k:], re.M | re.S) if m[1] in OURS]
    text = full[:k] + "".join(mine) + "}\n"
    if not out.exists() or out.read_text(encoding="utf-8") != text:
        out.write_text(text, encoding="utf-8")
    return out


_corner = pdks.corner_file


def synth(name: str, recipe: str, ours: bool, target: int = 1000) -> dict:
    d = EXTRA.get(name) or asic.designs()[name]
    d = asic.Design(("handcell_with_" if ours else "handcell_plain_") + name, d.top, d.files, d.opts, "")
    a = argparse.Namespace(pdk="sky130", corner="tt", recipe=recipe, target=target, adder=None, icg=False, enflop=False, only="", set=[], netlist=True)
    base = own.LIB0["tt"]
    pdks.corner_file = lambda p, c: (library() if ours else base) if p["key"] == "sky130" and c == "tt" else _corner(p, c)
    try:
        j = asic.Job(d, a)
        s = j.run()
    finally:
        pdks.corner_file = _corner
    if s.get("missing"):
        sys.exit(f"没有找到 {s['missing']}")
    s["net"], s["design"] = j.file(".v"), d
    return s


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("designs", nargs="*")
    ap.add_argument("--prove", action="store_true")
    ap.add_argument("--list", action="store_true", help="九种设置都列出来")
    a = ap.parse_args()
    bad = 0
    print(f"{len(SETTINGS)} 种设置里最好的。用了几个：最小的那一份里 {' '.join(cells.GATES)} 各几个")
    print("设计         面积 µm²：原来  加四个门     差   延迟 ps：原来  加四个门     差   用了几个")
    for name in a.designs or DEFAULT:
        rows = {ours: [synth(name, r, ours, t) for r, t in SETTINGS] for ours in (False, True)}
        if a.list:
            for (r, t), x, y in zip(SETTINGS, rows[False], rows[True]):
                print(f"    {r:<6}{t:>7}{x['area']:>10.0f}{y['area']:>10.0f}{100 * (y['area'] / x['area'] - 1):>7.1f}%{x['delay_ps']:>10.0f}{y['delay_ps']:>8.0f}")
        small = {k: min(v, key=lambda s: s["area"]) for k, v in rows.items()}
        fast = {k: min(v, key=lambda s: s["delay_ps"]) for k, v in rows.items()}
        n = {c["cell"]: c["count"] for c in small[True]["cells"]}
        used = [next((v for k, v in n.items() if k.endswith(o)), 0) for o in OURS]
        x, y, u, v = small[False]["area"], small[True]["area"], fast[False]["delay_ps"], fast[True]["delay_ps"]
        print(f"{name:<13}{x:>14.0f}{y:>10.0f}{100 * (y / x - 1):>7.1f}%{u:>14.0f}{v:>10.0f}{100 * (v / u - 1):>7.1f}%   {' '.join(map(str, used))}", flush=True)
        if a.prove:
            for s in small.values():
                ok, why = J.prove(C.read(s["net"], s["design"].top), s["design"].files, s["design"].top, params=s["design"].params)
                bad += not ok
                print(f"    {'PASS' if ok else 'FAIL'}  {s['design'].name}：{why[:160]}", flush=True)
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())

"""插 scan chain：把网表里的触发器换成扫描触发器，再首尾相接串成一条移位寄存器。

    python3 py/scan.py build/wdt.json build/wdt_scan.json

多出三个引脚：scan_en 为 1 时每个时钟沿整条链移一位；scan_in 从一头进，scan_out 从另一头出。
换之前先检查两条规矩：每个触发器的时钟都直接来自输入引脚；用到的触发器在库里有对应的扫描型号。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from netlist import PREFIX, natural, read_liberty

# 库里的命名：前面加一个 s 就是带扫描的型号，驱动强度不变
FLOPS = {"dfxtp", "dfrtp", "dfstp", "edfxtp"}


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    design = json.loads(src.read_text(encoding="utf-8"))
    top, mod = next((m, d) for m, d in design["modules"].items() if d.get("cells"))
    lib = read_liberty()
    names = {b: (nm if len(v["bits"]) == 1 else f"{nm}[{k}]")
             for nm, v in sorted(mod["netnames"].items(), key=lambda kv: -len(kv[0])) for k, b in enumerate(v["bits"])}
    inputs = {b for p in mod["ports"].values() if p["direction"] == "input" for b in p["bits"]}
    flops = [(names[c["connections"]["Q"][0]], c) for c in mod["cells"].values() if lib.get(c["type"], {}).get("next")]
    flops.sort(key=lambda x: natural(x[0]))

    # ── 规矩 ──
    bad = [f"{q} 的时钟来自 {names[c['connections']['CLK'][0]]}，不是输入引脚：移位的时候推不动它" for q, c in flops
           if c["connections"]["CLK"][0] not in inputs]
    bad += [f"{q} 用的 {c['type']} 没有对应的扫描型号" for q, c in flops if c["type"][len(PREFIX):].rsplit("_", 1)[0] not in FLOPS]
    if bad:
        print(f"FAIL  {top}：{len(bad)} 个触发器不能放进 scan chain")
        for t in bad[:6]:
            print("      " + t)
        return 1

    # ── 换单元、串链 ──
    before = sum(lib[c["type"]]["area"] for c in mod["cells"].values())
    free = 1 + max(b for v in mod["netnames"].values() for b in v["bits"] if isinstance(b, int))
    scan_en, scan_in = free, free + 1
    link = scan_in
    for _, c in flops:
        c["type"] = PREFIX + "s" + c["type"][len(PREFIX):]
        c["connections"]["SCE"] = [scan_en]
        c["connections"]["SCD"] = [link]                    # 接上一个触发器的输出
        link = c["connections"]["Q"][0]
    for name, way, bit in (("scan_en", "input", scan_en), ("scan_in", "input", scan_in), ("scan_out", "output", link)):
        mod["ports"][name] = {"direction": way, "bits": [bit]}
        mod["netnames"][name] = {"hide_name": 0, "bits": [bit], "attributes": {}}
    after = sum(lib[c["type"]]["area"] for c in mod["cells"].values())
    dst.write_text(json.dumps(design), encoding="utf-8")
    print(f"PASS  {top}：{len(flops)} 个触发器串成一条链，{flops[0][0]} 最靠近 scan_in，{flops[-1][0]} 最靠近 scan_out")
    print(f"      面积 {before:,.1f} → {after:,.1f} µm²，多了 {100 * (after / before - 1):.1f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())

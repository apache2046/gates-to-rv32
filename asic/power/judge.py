#!/usr/bin/env python3
"""检查练习：python3 judge.py 名字 文件。make ex-NAME 用的就是它：先看功能，再量功耗。
python3 judge.py lowbits：练习 slowcnt 的答案里，低位留几位最省。"""
from __future__ import annotations

import json
import re
import sys

import flow
from flow import B, HERE, ROOT, cellsim

LEDGER = {"wire": 0.81, "clock": 648.0, "ratio": 0.4444, "energy": 91.0}
CASES = {"gate": ("tapline", 150.0), "slowcnt": ("slowcnt", 40.0)}          # 顶层模块，功耗上限（µW）


def ledger(path) -> bool:
    text, ok = path.read_text(encoding="utf-8"), True
    for k, want in LEDGER.items():
        m = re.search(rf"^{k}\b[^=]*=\s*([-\d.eE+]+)", text, re.M)
        got = float(m[1]) if m else None
        good = got is not None and abs(got / want - 1) < 0.02
        ok &= good
        print(("  ok    " if good else "  不对  ") + f"{k:<7} " + (f"{got:g}" if got is not None else "还没有填"))
    return ok


def measure(top: str, path) -> tuple[bool, float, float]:
    """RTL 仿真、综合、门级仿真、算功耗。返回 (功能对不对, 合计功耗 µW, 面积 µm²)。"""
    out = B / f"ex_{path.stem}_rtl"
    B.mkdir(exist_ok=True)
    flow.sh(["iverilog", "-g2012", "-s", f"tb_{top}", "-o", f"{out}.vvp", ROOT / "asic/rtl/icg.sv", path, f"tb/tb_{top}.sv"])
    text = flow.sh(["vvp", "-n", f"{out}.vvp"])
    if path.parent != B:
        print("  " + "\n  ".join(t for t in text.splitlines() if "VCD" not in t))
    if "PASS" not in text:
        return False, 0, 0
    tag = f"pwex_{path.parent.name}_{path.stem}"
    table = B / f"{tag}.txt"
    table.write_text(f"{tag} | {top} | asic/cells/icg_{{pdk}}.sv {path.relative_to(ROOT)} | | 练习\n", encoding="utf-8")
    net = flow.netlist(tag, table=table)
    sim = flow.bench(top, net)
    p = flow.power(net, sim["vcd"], scope=f"tb_{top}/dut", top=top, name=f"power_{tag}")
    return True, p["groups"]["Total"]["total"] + (p["clkcap"] or 0) * 1.8 * 1.8 * 50, flow.summary[net]["area"]


def graybus(path) -> bool:
    """bus 的每一位都要由触发器直接驱动：异或放在触发器后面，长线上会有毛刺，零延迟的仿真看不出来。"""
    out = B / f"graybus_{path.parent.name}.json"
    flow.sh(["yosys", "-q", "-p", f"read_verilog -sv {path}; hierarchy -top tx; proc; flatten; opt_clean; write_json {out}"])
    mod = json.loads(out.read_text(encoding="utf-8"))["modules"]["tx"]
    q = {b for c in mod["cells"].values() if "dff" in c["type"] for b in c["connections"]["Q"]}
    ok = all(b in q for b in mod["ports"]["bus"]["bits"])
    print("  ok    bus 的每一位都直接来自触发器" if ok else "  不对  bus 不是从触发器直接出来的：触发器后面还有逻辑，长线上会出毛刺")
    return ok


def design(name: str, path) -> bool:
    top, limit = CASES[name]
    works, total, area = measure(top, path)
    if not works:
        return False
    good = total <= limit
    print(("  ok    " if good else "  不对  ") + f"门级网表的功能也对；合计功耗 {total:.0f} µW（含时钟线），上限 {limit:.0f}，面积 {area:.0f} µm²")
    return good


def lowbits() -> int:
    text = (HERE / "sol/slowcnt.sv").read_text(encoding="utf-8")
    B.mkdir(exist_ok=True)
    print("低位留几位     合计功耗 µW     面积 µm²")
    for n in (1, 2, 3, 4, 5, 6, 8, 12):
        f = B / f"low{n}.sv"
        f.write_text(text.replace("LOW = 4", f"LOW = {n}"), encoding="utf-8")
        works, total, area = measure("slowcnt", f)
        print(f"{n:6d}          {total:8.1f}        {area:8.0f}" + ("" if works else "   功能不对"))
    return 0


def main(argv: list[str]) -> int:
    if argv == ["lowbits"]:
        return lowbits()
    name, path = argv[0], (HERE / argv[1]).resolve()
    ok = {"ledger": ledger, "graybus": graybus}[name](path) if name in ("ledger", "graybus") else design(name, path)
    print(f"PASS  {name}" if ok else f"FAIL  {name}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

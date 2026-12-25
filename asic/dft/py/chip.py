"""做一颗坏芯片：真的把网表改坏一处，写出 Verilog。

    python3 py/chip.py build/wdt8_scan.json good build/chip.v              好的一颗
    python3 py/chip.py build/wdt8_scan.json "cnt[3]/0" build/chip.v        cnt[3] 这根线固定为 0 的一颗

改网表的是 Yosys，不经过我们自己写的故障仿真器，所以拿它来核对才算独立。
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from fsim import Fault, all_faults, fault_name
from netlist import Netlist


def edit(nl: Netlist, f: Fault) -> list[str]:
    """把故障 f 变成几条 Yosys 命令。"""
    tie = f"1'b{f.v}"
    if f.gate >= 0:                                              # 只坏一个引脚：把它改接到常数上
        return [f"connect -port {nl.gname[f.gate]} {nl.pins[f.gate][f.pin]} {tie}"]
    if f.net in nl.driver:                                       # 整根线，由某个门驱动
        g = nl.driver[f.net]
        cell, pin = nl.gname[g], nl.outpin(g)
    elif f.net in nl.qpin:                                       # 整根线，由触发器驱动
        cell, pin = nl.qpin[f.net], "Q"
    else:                                                        # 输入引脚：它通到的每个门都改接到常数上
        return [f"connect -port {nl.gname[g]} {nl.pins[g][k]} {tie}" for g, k in nl.loads[f.net]]
    # 先拔掉原来的驱动者，再接常数。不拔的话一根线有两个驱动者，仿真出来是 x
    return ["add -wire loose 1", f"connect -port {cell} {pin} loose", f"connect -nounset -set {nl.name[f.net]} {tie}"]


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    path, want, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    nl = Netlist(path)
    script = [f"read_json {path}", f"cd {nl.top}"]
    if want != "good":
        f = next((x for x in all_faults(nl) if fault_name(nl, x) == want), None)
        if f is None:
            raise SystemExit(f"没有叫 {want} 的故障。名字的样子：{'、'.join(fault_name(nl, x) for x in all_faults(nl)[4:40:12])}")
        script += edit(nl, f)
    script += ["cd ..", f"write_verilog -noattr {out}"]
    subprocess.run(["yosys", "-q", "-p", "; ".join(script)], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

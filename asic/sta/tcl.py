#!/usr/bin/env python3
"""用 OpenSTA 跑一个短的 Tcl 脚本：先把工艺库和网表读进来、链接好，再执行脚本，屏幕上看到的就是 OpenSTA 自己的话。

    python3 tcl.py mcp.tcl mul2 MODE=both T=5          mul2 登记在 designs.txt 里：先综合，再交给 OpenSTA
    python3 tcl.py ocv.tcl tree.v TOP=tree             直接给一份门级网表
    开关 --corner tt|ss|ff（默认 tt）、--recipe area|speed

写成 名字=值 的参数，在脚本里就是同名的 Tcl 变量。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import sta
from sta import HERE, P, pdks


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    opt = lambda name, default: argv[argv.index(name) + 1] if name in argv else default
    corner = opt("--corner", "tt")
    script, design = argv[0], argv[1]
    names = [re.fullmatch(r"(\w+)=(.*)", a).groups() for a in argv[2:] if re.fullmatch(r"\w+=.*", a)]
    if design.endswith(".v"):
        net, top = HERE / design, dict(names).get("TOP", Path(design).stem)
    else:
        a = sta.options([design, "--recipe", opt("--recipe", "area")])
        net, top = sta.ROOT / sta.netlist(design, a)["verilog"], sta.asic.designs(sta.TABLE)[design].top
    out = sta.run(f"{Path(script).stem}_{Path(design).stem}", [f"set {k} {{{v}}}" for k, v in names]
                  + [f"read_liberty {pdks.corner_file(P, corner)}", f"read_verilog {net}", f"link_design {top}", f"source {HERE / script}"])
    print(out.replace(P["prefix"], "").rstrip())
    return 1 if re.search(r"^FAIL", out, re.M) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

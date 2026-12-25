#!/usr/bin/env python3
"""Yosys 把 rtl/ 里的模块认成了什么元件，放进 FPGA 要用多少资源。

    python3 -B made.py skid fifo           只看这几个
    python3 -B made.py                     全部
    python3 -B made.py --fpga ram_rf       再加上 iCE40 和 ECP5 各用多少资源
    python3 -B made.py --json --fpga       给生成网页的脚本用
    python3 -B made.py --file bad/ram_reset.sv    看别的文件（里面的每个模块）

元件一栏由 tools/svcells.py 给出：只做到“字级”，看到的是加法器、选择器、触发器，不再往下拆成门。
存储器再多说一句：读口是同步还是异步，同一拍读写同一地址时读到什么（Yosys 从代码里推出来的，见 $mem_v2 的参数）。
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
import svcells  # noqa: E402
from env import tool_env  # noqa: E402

PKG = ["rtl/alu_pkg.sv", "rtl/pkt_pkg.sv"]
FPGA = {"ice40": "synth_ice40", "ecp5": "synth_ecp5"}
# 资源名 → 归到哪一类
KIND = {"SB_LUT4": "lut", "LUT4": "lut", "SB_CARRY": "carry", "CCU2C": "carry", "SB_RAM40_4K": "bram", "DP16KD": "bram", "PDPW16KD": "bram",
        "TRELLIS_DPR16X4": "lutram", "TRELLIS_FF": "ff", "PFUMX": "mux", "L6MUX21": "mux", "MULT18X18D": "dsp", "SB_MAC16": "dsp"}


def ys(script: str) -> str:
    r = subprocess.run(["yosys", "-p", script], cwd=HERE, env=tool_env(), capture_output=True, text=True, timeout=600)
    return r.stdout + r.stderr


def sources(file: str) -> list[str]:
    """这个文件单独读得进来就只读它；用到包、例化了别的模块，再带上 rtl/ 里的其余文件。"""
    text = (HERE / file).read_text(encoding="utf-8")
    rest = sorted(str(p.relative_to(HERE)) for p in (HERE / "rtl").glob("*.sv") if not p.stem.endswith("_pkg") and str(p.relative_to(HERE)) != file)
    needs = [f for f in rest if re.search(rf"\b{Path(f).stem}\s*(#|u_|\w+\s*\()", re.sub(r"//.*", "", text))]
    return [p for p in PKG if Path(p).stem + "::" in text] + needs + [file]


def ports_of(files: list[str], top: str) -> list[dict]:
    """每块存储器的读口：同步还是异步，同址读写时的行为。"""
    out = ys(f"read_verilog -sv {' '.join(files)}; hierarchy -top {top}; proc; flatten; opt; memory -nomap; dump t:$mem_v2")
    found = []
    for blk in re.findall(r"cell \$mem_v2 .*?end\n", out, re.S):
        p = dict(re.findall(r"parameter \\(\w+) (\S+)", blk))

        def bits(name):                                     # 1'0、513'000…
            return p.get(name, "").split("'")[-1]
        rd = int(p.get("RD_PORTS", "0"))
        clk = bits("RD_CLK_ENABLE")
        found.append({"width": int(p.get("WIDTH", "0")), "depth": int(p.get("SIZE", "0")), "rd": rd, "wr": int(p.get("WR_PORTS", "0")),
                      "sync": "1" in clk, "collide": "随便" if "1" in bits("RD_COLLISION_X_MASK") else "新值" if "1" in bits("RD_TRANSPARENCY_MASK") else "旧值",
                      "init": "x" not in bits("INIT") if bits("INIT") else False})
    return found


def resources(files: list[str], top: str, flow: str) -> dict[str, int]:
    out = ys(f"read_verilog -sv {' '.join(files)}; {flow} -top {top}; stat")
    if "Printing statistics" not in out:
        return {"error": 1}
    n: dict[str, int] = {}
    for count, cell in re.findall(r"^\s+(\d+)\s+([A-Z]\w+)\s*$", out[out.rindex("Printing statistics"):], re.M):
        kind = KIND.get(cell) or ("ff" if cell.startswith("SB_DFF") else None)
        if kind:
            n[kind] = n.get(kind, 0) + int(count)
    return n


def parse(out: str) -> list[dict]:
    """从 stat -width 的输出里取出字级元件，写法和 tools/svcells.py 一样。"""
    found = []
    for count, name in re.findall(r"^\s+(\d+)\s+(\$[\w.]+)\s*$", out[out.rindex("Printing statistics"):], re.M):
        m = re.match(r"(\$[a-z_]+?(?:_v2)?)_(\d+)(?:_(\d+))?$", name)
        kind, width, ways = (m.group(1), int(m.group(2)), int(m.group(3) or 0)) if m else (name, 0, 0)
        if kind != "$scopeinfo":                        # 展平层次留下的记录，不是元件
            found.append({"type": kind, "width": 0 if kind in ("$shift", "$shiftx") else width, "ways": ways, "count": int(count),
                          "name": svcells.NAMES.get(kind, kind)})
    return found


def cells(files: list[str], top: str) -> dict:
    """和 svcells.cells 是同一串 Yosys 命令，但在实验目录里运行：rom.sv 里 $readmemh 的路径是相对这里的。"""
    out = ys(f"read_verilog -sv {' '.join(files)}; hierarchy -top {top}; proc; flatten; opt; memory -nomap; opt -mux_undef; check; stat -width")
    if "Printing statistics" not in out:
        return {"module": top, "cells": [], "error": next((t.strip() for t in out.splitlines() if "ERROR" in t), "没有统计结果")}
    return {"module": top, "cells": parse(out), "warnings": list(dict.fromkeys(t.strip() for t in out.splitlines() if t.startswith("Warning:")))}


def one(job: tuple[str, str, bool]) -> dict:
    file, top, fpga = job
    files = sources(file)
    r = cells(files, top)
    r["file"] = file
    if any(c["type"] == "$mem_v2" for c in r["cells"]):
        r["mem"] = ports_of(files, top)
    if fpga and not r.get("error"):
        for name, flow in FPGA.items():
            r[name] = resources(files, top, flow)
    return r


UNIT = [("lut", "LUT"), ("carry", "进位"), ("ff", "触发器"), ("bram", "块 RAM"), ("lutram", "LUT RAM"), ("dsp", "乘法块"), ("mux", "LUT 扩展选择器")]


def res_text(d: dict[str, int]) -> str:
    return " · ".join(f"{name} {d[k]}" for k, name in UNIT if d.get(k)) or "不占资源"


def mem_text(m: dict) -> str:
    read = f"{'同步' if m['sync'] else '异步'}读" + (f"，同址读写时读到{m['collide']}" if m["sync"] and m["wr"] else "")
    return f"{m['depth']}×{m['width']} 位，{m['rd']} 个{read}，{m['wr']} 个写口" + ("，带初值" if m["init"] else "")


def main(argv: list[str]) -> int:
    fpga = "--fpga" in argv
    if "--file" in argv:
        k = argv.index("--file")
        jobs = [(argv[k + 1], m, fpga) for m in svcells.modules(HERE / argv[k + 1])]
    else:
        want = [a for a in argv if not a.startswith("--")]
        files = [f"rtl/{w}.sv" for w in want] or sorted(str(p.relative_to(HERE)) for p in (HERE / "rtl").glob("*.sv") if not p.stem.endswith("_pkg"))
        jobs = [(f, m, fpga) for f in files for m in svcells.modules(HERE / f)]
    with cf.ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(one, jobs))
    if "--json" in argv:
        print(json.dumps(rows, ensure_ascii=False))
        return 0
    for r in rows:
        print(f"{r['module']}：{svcells.text(r)}")
        for m in r.get("mem", []):
            print("    存储器 " + mem_text(m))
        for name in FPGA:
            if name in r:
                print(f"    {name:<6} {res_text(r[name])}")
    return 1 if any(r.get("error") for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

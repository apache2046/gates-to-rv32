#!/usr/bin/env python3
"""布完线的寄存器堆有多耗电：不用估计的翻转率，拿处理器真的跑程序时的读写去喂它。

    python3 rf_power.py trace                 跑一遍处理器（RTL），把寄存器堆的输入记进 rec/trace_sort.txt、rec/trace_crc.txt
    python3 rf_power.py 版图名 …              仿真（带提取出来的延迟），数翻转，OpenSTA 算功耗，100 MHz，典型工艺角

读出的值和喂给 RTL 的结果逐个周期比，不一样就报错：顺便又查了一遍功能。

单元里面的和漏电用 OpenSTA 的数。线和负载自己数：每根线翻了几次 × ½CV²。OpenSTA 把一根线记在推它的单元名下，由输入引脚直接推的线没有单元推，它就不算。
有的版图把写数据线直接接在引脚上，漏掉的有三分之一；几种版图放在一起比，必须都算进去。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE.parent / "lib"), str(ROOT / "asic/power"), str(ROOT / "tools")]
import cellnet as C  # noqa: E402
import cellsim  # noqa: E402
import judge as J  # noqa: E402
import pnr  # noqa: E402
import rf_check as K  # noqa: E402
from cellnet import LIB  # noqa: E402

B, REC = HERE / "build" / "power", HERE / "rec"
PROGS = ("sort", "crc")


def trace() -> None:
    REC.mkdir(exist_ok=True)
    d = B / "trace"
    d.mkdir(parents=True, exist_ok=True)
    src = [ROOT / f"cpu/{x}" for x in ("common/alu_pkg.sv", "common/rv_pkg.sv", "common/alu.sv", "common/regfile.sv", "common/decoder.sv", "common/lsu.sv", "trap/csr.sv", "trap/core_trap.sv", "tb/synth_top.sv")]
    K.sh(["iverilog", "-g2012", "-DCORE=core_trap", "-DTRAPS", "-DDEPTH=1", "-s", "tb_gl", "-s", "rf_trace", "-o", "t.vvp", *src, ROOT / "asic/power/tb/tb_gl.sv", HERE / "tb/rf_trace.sv"], cwd=d)
    for p in PROGS:
        K.sh([sys.executable, "-B", ROOT / "tools/rvasm.py", ROOT / f"asic/power/prog/{p}.s", "-o", d / f"{p}.hex"], cwd=d)
        out = K.sh(["vvp", "-n", "t.vvp", f"+hex={p}.hex", "+max=2100", f"+trace={p}.txt"], cwd=d)
        lines = [x for x in (d / f"{p}.txt").read_text(encoding="utf-8").split("\n") if x and "x" not in x][:2100]
        (REC / f"trace_{p}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        w = sum(x[0] == "1" for x in lines) / len(lines)
        print(f"{p}：{len(lines)} 个周期，{100 * w:.0f}% 的周期在写；{out.strip().splitlines()[-1]}")


def nets(d: Path, top: str, vcd: Path) -> tuple[float, float]:
    """→（全部的线，其中由输入引脚直接推的），µW。C 是提取的连线电容，加上接着的输入脚，输出口再加 5 fF。"""
    m = C.read(d / "out.v", top)
    cap: dict = {}
    for c in m["cells"].values():
        pins = {p["name"]: p["capacitance"] or 0.0 for p in C.INFO[c["type"]]["pins"]}
        for q, (b, *_) in c["connections"].items():
            cap[b] = cap.get(b, 0.0) + pins[q]
    for p in m["ports"].values():
        if p["direction"] == "output":
            for b in p["bits"]:
                cap[b] = cap.get(b, 0.0) + 0.005
    spef = (d / "net.spef").read_text(encoding="utf-8")
    if "*C_UNIT 1 PF" not in spef:
        sys.exit("SPEF 的电容单位不是 pF")
    names = dict(re.findall(r"^(\*\d+) (\S+)$", spef, re.M))
    wire = {names.get(a, a).replace("\\", ""): float(c) for a, c in re.findall(r"^\*D_NET (\S+) (\S+)", spef, re.M)}
    total = {}
    for n, x in m["netnames"].items():
        for i, b in enumerate(x["bits"]):
            k = n.lstrip("\\") if len(x["bits"]) == 1 else f"{n.lstrip(chr(92))}[{i}]"
            if k in wire:
                total[k] = wire[k] + cap.get(b, 0.0)
    ids, last, flips, first, now = {}, {}, {}, None, 0
    for x in vcd.read_text(encoding="utf-8").split("\n"):
        if x.startswith("$var"):
            t = x.split()
            ids.setdefault(t[3], (t[4].lstrip("\\"), int(t[2])))
        elif x[:1] == "#":
            now = int(x[1:])
            first = now if first is None else first
        elif x[:1] in ("0", "1") or x[:1] == "b":
            v, k = x[1:].split() if x[0] == "b" else (x[0], x[1:].strip())
            ref, w = ids[k]
            v = v.rjust(w, "0")
            for i, (a, b) in enumerate(zip(reversed(last.get(k, v)), reversed(v))):
                if a != b and a in "01" and b in "01":
                    n = ref if w == 1 else f"{ref}[{i}]"
                    flips[n] = flips.get(n, 0) + 1
            last[k] = v
    port = {k if len(p["bits"]) == 1 else f"{k}[{i}]" for k, p in m["ports"].items() if p["direction"] == "input" for i in range(len(p["bits"]))}
    each = {k: 1e6 * 0.5 * total.get(k, 0.0) * 1.8 ** 2 * n / (now - first) for k, n in flips.items()}      # pF · V² / ps → µW
    return sum(each.values()), sum(v for k, v in each.items() if k in port)


def one(name: str, prog: str, late: float = 0.7) -> dict:
    """late：输入在时钟升起以后多久变。0.7 ns 比真的触发器晚一点：Icarus 从 SDF 里只认得每个输入引脚的一根分叉的延迟，别的分叉当成 0，触发器版会因此提前收到数据。"""
    d = pnr.OUT / name
    top = re.search(r"^link_design (\S+)", (d / "run.tcl").read_text(encoding="utf-8"), re.M)[1]
    w = B / name
    w.mkdir(parents=True, exist_ok=True)
    cellsim.write(d / "out.v", w / "cells.v")
    sdf = K.delays(d, top, "tt")
    defs = [f"-DDUT={top}", f'-DSDF="{sdf}"', f'-DTRACE="{REC / f"trace_{prog}.txt"}"', f'-DOUT="{prog}.out"', f'-DVCD="{prog}.vcd"']
    K.sh(["iverilog", "-g2012", "-gspecify", "-ginterconnect", "-Ttyp", *defs, "-s", "tb_rf_power", "-o", "p.vvp", "cells.v", d / "out.v", HERE / "tb/tb_rf_power.sv"], cwd=w)
    out = K.sh(["vvp", "-n", "p.vvp", f"+late={late}"], cwd=w)
    if "DONE" not in out:
        sys.exit(out[-500:])
    (w / "p.tcl").write_text(f"read_liberty {LIB['tt']}\nread_verilog {d / 'out.v'}\nlink_design {top}\nread_spef {d / 'net.spef'}\ncreate_clock -name c -period 10 [get_ports clk]\nset_propagated_clock c\n"
                             f"set_input_transition 0.1 [all_inputs]\nset_load 0.005 [all_outputs]\nread_vcd -scope tb_rf_power/dut {prog}.vcd\nreport_activity_annotation\nreport_power\nexit\n", encoding="utf-8")
    exe = J.STA if J.STA.exists() else J.VENV_STA
    log = K.sh([exe, "-no_splash", "-exit", "p.tcl"], cwd=w)
    (w / f"{prog}.log").write_text(log, encoding="utf-8")
    row = lambda k: next(([1e6 * float(x) for x in m[1].split()[:4]] for m in [re.search(rf"^{k}\s+(\S+\s+\S+\s+\S+\s+\S+)", log, re.M)] if m), [0] * 4)
    wires, given = nets(d, top, w / f"{prog}.vcd")
    (w / f"{prog}.vcd").unlink()
    return {"total": row("Total")[0] + row("Total")[2] + wires, "wires": wires, "given": given, "sta": row("Total")[3], "clock": row("Clock")[3], "seq": row("Sequential")[3], "comb": row("Combinational")[3], "leak": row("Total")[2], "out": (w / f"{prog}.out").read_text()}


def gold(prog: str) -> str:
    """同样的输入喂给 RTL，读出来应当是什么。"""
    w = B / "rtl"
    w.mkdir(parents=True, exist_ok=True)
    K.sh(["iverilog", "-g2012", "-DDUT=regfile #(.BYPASS (1'b1))", f'-DTRACE="{REC / f"trace_{prog}.txt"}"', f'-DOUT="{prog}.out"', f'-DVCD="{prog}.vcd"', "-s", "tb_rf_power", "-o", "p.vvp", K.RTL, HERE / "tb/tb_rf_power.sv"], cwd=w)
    K.sh(["vvp", "-n", "p.vvp"], cwd=w)
    return (w / f"{prog}.out").read_text(encoding="utf-8")


def measure(name: str) -> dict:
    return {p: one(name, p) for p in PROGS}


if __name__ == "__main__":
    if sys.argv[1:] == ["trace"]:
        trace()
        sys.exit()
    if not (REC / "trace_sort.txt").exists():
        trace()
    want, bad = {p: gold(p) for p in PROGS}, 0
    print(f"{'':<34}" + "".join(f"{p + ' µW':>9}{'引脚推的线':>7}{'（OpenSTA）':>8}" for p in PROGS))
    for n in sys.argv[1:]:
        r = measure(n)
        for p in PROGS:
            wrong = sum(a != b for a, b in zip(r[p]["out"].split("\n"), want[p].split("\n")))
            if wrong or len(r[p]["out"]) != len(want[p]):
                bad += 1
                print(f"FAIL  {n}：跑 {p} 时有 {wrong} 个周期读出的值和 RTL 不一样")
        print(f"{n.removeprefix('handplace_')[:33]:<34}" + "".join(f"{r[p]['total']:>10.0f}{r[p]['given']:>12.0f}{r[p]['sta']:>13.0f}" for p in PROGS))
        (pnr.OUT / n / "power.json").write_text(json.dumps({p: {k: v for k, v in r[p].items() if k != "out"} for p in PROGS}), encoding="utf-8")
    sys.exit(bool(bad))

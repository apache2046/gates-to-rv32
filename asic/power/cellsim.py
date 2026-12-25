#!/usr/bin/env python3
"""给门级网表用到的每种单元写一个仿真模型：功能照抄 .lib 里的 function，延迟留成空的，等 SDF 来填。

    python3 cellsim.py 网表.v 输出.v [--corner tt]

生成的模型长这样：
    module sky130_fd_sc_hd__nand2_1 (output Y, input A, input B);
        assign Y = (~A) | (~B);
        specify (A => Y) = (0, 0); (B => Y) = (0, 0); endspecify       // 单位 ns，由 SDF 改写成这个实例自己的延迟
    endmodule
触发器和锁存器的初值都是 0：真实芯片上电时是随机的，这里只关心功耗，省去一段全是 x 的开头。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import libview  # noqa: E402

TIMING = ROOT / ".tools/pdk/sky130_fd_sc_hd/timing"
CORNER = {"tt": "tt_025C_1v80", "ss": "ss_100C_1v60", "ff": "ff_n40C_1v95"}


def lib_path(corner: str = "tt") -> Path:
    return TIMING / f"sky130_fd_sc_hd__{CORNER[corner]}.lib"


def expr(s: str) -> str:
    """Liberty 的布尔式 → Verilog：! 是取反，* 和 & 是与，+ 和 | 是或。"""
    return s.replace("!", "~").replace("*", "&").replace("+", "|")


def model(c: dict) -> str:
    pins = [p for p in c["pins"] if p["direction"] in ("input", "output")]
    outs = [p for p in pins if p["direction"] == "output"]
    ins = [p["name"] for p in pins if p["direction"] == "input"]
    head = f"module {c['name']} (" + ", ".join(f"{p['direction']} {p['name']}" for p in pins) + ");"
    body, spec = [], []
    if c["kind"] in ("ff", "latch"):
        g = (c["ff"] or c["latch"])[0]
        state, inv = g["vars"][0], g["vars"][1] if len(g["vars"]) > 1 else ""
        body.append(f"reg {state}; initial {state} = 1'b0;" + (f" wire {inv} = ~{state};" if inv else ""))
        clk = expr(g.get("clocked_on") or g.get("enable"))
        clear, preset = g.get("clear"), g.get("preset")
        if c["kind"] == "ff":
            edge = "negedge" if clk.startswith("(~") or clk.startswith("~") else "posedge"
            pin = re.search(r"\w+", clk)[0]
            events = [f"{edge} {pin}"] + [f"{'negedge' if '!' in x else 'posedge'} {re.search(r'[A-Z_]+', x)[0]}" for x in (clear, preset) if x]
            steps = "".join(f"if ({expr(x)}) {state} <= 1'b{v}; else " for x, v in ((clear, 0), (preset, 1)) if x)
            body.append(f"always @({' or '.join(events)}) {steps}{state} <= {expr(g['next_state'])};")
            spec += [f"({edge} {pin} => ({p['name']} +: {pin})) = (0, 0);" for p in outs]
        else:
            body.append(f"always @* if ({clk}) {state} = {expr(g['data_in'])};")
            spec += [f"({i} => {p['name']}) = (0, 0);" for p in outs for i in ins]
        body += [f"assign {p['name']} = {expr(p['function'])};" for p in outs]
    elif c["kind"] == "cg":                                  # 时钟门控：时钟为 0 时让使能进来，为 1 时关住
        en = " | ".join(i for i in ins if i != "CLK")
        body += ["reg M0; initial M0 = 1'b0;", f"always @* if (~CLK) M0 = {en};", f"assign {outs[0]['name']} = CLK & M0;"]
        spec += [f"(CLK => {outs[0]['name']}) = (0, 0);"]
    else:
        for p in outs:
            if not p["function"]:
                continue
            body.append(f"assign {p['name']} = {expr(p['function'])};")
            spec += [f"({i} => {p['name']}) = (0, 0);" for i in ins if re.search(rf"\b{i}\b", p["function"])]
    text = [head] + ["    " + b for b in body] + (["    specify " + " ".join(spec) + " endspecify"] if spec else []) + ["endmodule"]
    return "\n".join(text) + "\n"


def write(netlist: Path, out: Path, corner: str = "tt") -> int:
    used = set(re.findall(r"^\s*(sky130_fd_sc_hd__\w+)\s", netlist.read_text(encoding="utf-8"), re.M))
    by = {c["name"]: c for c in libview.load(lib_path(corner))["cells"]}
    lost = used - set(by)
    if lost:
        sys.exit(f"库里没有：{' '.join(sorted(lost))}")
    out.write_text("// 由 cellsim.py 按 .lib 里的 function 生成\n`timescale 1ns/1ps\n" + "\n".join(model(by[n]) for n in sorted(used)), encoding="utf-8")
    return len(used)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    n = write(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[sys.argv.index("--corner") + 1] if "--corner" in sys.argv else "tt")
    print(f"{sys.argv[2]}：{n} 种单元")

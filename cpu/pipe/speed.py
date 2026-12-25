#!/usr/bin/env python3
"""几颗处理器到底谁快（make speed 调用）：周期数 × 时钟周期，都从真实的仿真和工具报告里来。

用法：python3 -B speed.py [cycles|fpga|memsize|sky130|sweep] [--cores single,multi,naive,pipe,brid] [--json] [--fresh]
  cycles   每颗核跑同样的程序，各用多少个周期（Icarus 仿真）
  fpga     处理器 + 64 个字的存储器，放进 iCE40 HX8K 和 ECP5-25：多少资源、最高频率（3 个布局种子取中位数）
  memsize  同一颗核，存储器从 64 个字加到 4096 个字，ECP5-25 上的最高频率
  sky130   综合成 sky130 的标准单元（tools/asic.py），用 OpenSTA 算最短的时钟周期。存储器在外面，读出要多久由 --tmem 指定
  sweep    同上，存储器的读出时间从 0 到 6 ns
  不写     cycles、fpga、sky130 都做
naive 是关掉三个开关的朴素流水线：它跑不对一般的程序，只用来量对付 hazard 的电路自己要花多少时间
结果记在 build/speed.json，源文件没有变就直接用上次的。cpu/multi 还没有写好时，那一栏空着。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import pdks  # noqa: E402
import rvasm  # noqa: E402
from env import tool_env  # noqa: E402

OUT = HERE / "build" / "speed"
COMMON = [ROOT / "cpu/common" / f"{n}.sv" for n in ("alu_pkg", "rv_pkg", "alu", "regfile", "decoder", "lsu")]
CORES = {     # 名字：(中文名, 源文件, 顶层模块, 宏, tools/asic.py 里登记的名字)
    "single": ("单周期", [ROOT / "cpu/single/core_single.sv"], "core_single", "", "core_single"),
    "multi": ("多周期", [ROOT / "cpu/multi/regfile_1r.sv", ROOT / "cpu/multi/core_multi.sv"], "core_multi", "-DONE_PORT", "core_multi"),
    "naive": ("朴素流水线", [OUT / "core_pipe__naive.sv"], "core_pipe", "", "pipe_naive"),
    "pipe": ("五级流水", [HERE / "core_pipe.sv"], "core_pipe", "", "core_pipe"),
    "brid": ("五级流水，分支在 ID 判定", [HERE / "alt/core_pipe__brid.sv"], "core_pipe", "", "pipe_brid"),
}
FPGA = {"ice40": "iCE40 HX8K", "ecp5": "ECP5-25"}
SEEDS = 3
SIZES = dict.fromkeys(("single", "multi", "pipe"), (64, 256, 1024, 4096))
PROGS = "sum fib call hello sort crc sieve copy".split()
VERSION = "5"                                                   # 本文件的做法变了就加一，旧结果作废
LOCK = threading.Lock()
JOBS = int(os.environ.get("JOBS", "2"))                        # 同时跑几个


def sh(cmd: str, cwd: Path = HERE) -> str:
    p = subprocess.run(cmd, shell=True, cwd=cwd, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = p.stdout.decode("utf-8", "replace")
    if p.returncode:
        raise RuntimeError(f"{cmd[:160]} …\n{out[-1500:]}")
    return out


def rel(p: Path) -> str:
    return os.path.relpath(p, HERE)


def essence(p: Path) -> bytes:
    """算钥匙用的内容：Verilog 去掉注释和空白，改几句注释不必重跑；别的文件原样。"""
    if not p.exists():
        return b""
    if p.suffix not in (".sv", ".svh"):
        return p.read_bytes()
    return re.sub(r"\s+", " ", re.sub(r"//[^\n]*", "", p.read_text(encoding="utf-8"))).encode()


class Store:
    """build/speed.json：钥匙（做了什么 + 全部源文件的内容）→ 结果。"""
    def __init__(self, fresh: bool):
        self.path = HERE / "build" / "speed.json"
        self.d = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() and not fresh else {}

    def get(self, what: str, files: list[Path], make):
        h = hashlib.sha256((VERSION + what).encode())
        for f in [*files, ROOT / ".tools/oss-cad-suite/VERSION"]:
            h.update(f.name.encode() + essence(f))
        k = h.hexdigest()[:20]
        if k not in self.d:
            res = make()
            with LOCK:
                self.d[k] = res
                self.path.write_text(json.dumps(self.d, ensure_ascii=False), encoding="utf-8")
        return self.d[k]


# ───────────────────────── 周期数 ─────────────────────────
def cycles(core: str) -> dict:
    """编译一次测试台，每个程序跑一遍，读出“共 N 个周期”。官方测试的 41 个合成一项。"""
    _, src, top, defs, _ = CORES[core]
    vvp = OUT / f"tb_{core}.vvp"
    tb = [ROOT / "cpu/tb/machine.sv", ROOT / "cpu/tb/tb_cpu.sv"]
    sh(f"iverilog -g2012 -DCORE={top} {defs} -s tb_cpu -o {vvp} " + " ".join(map(str, COMMON + src + tb)) + " 2> /dev/null")

    def one(hexf: Path) -> tuple[int, int]:
        m = re.search(r"共 (\d+) 个周期，(\d+) 条指令", sh(f"vvp -n {vvp} +hex={hexf} +max=2000000"))
        return int(m.group(1)), int(m.group(2))
    out = {}
    for name in PROGS:
        asm = next(p for p in (HERE / f"prog/{name}.s", ROOT / f"cpu/prog/{name}.s") if p.exists())
        hexf = OUT / f"{core}_{name}.hex"
        hexf.write_text("".join(f"{w:08x}\n" for w in rvasm.assemble(asm.read_text(encoding="utf-8")).words))
        out[name] = one(hexf)
    tests = [one(f) for f in sorted((ROOT / "cpu/tests/hex/small/rv32ui").glob("*.hex"))]
    out["official"] = (sum(c for c, _ in tests), sum(n for _, n in tests))
    return out


# ───────────────────────── FPGA ─────────────────────────
def fpga(core: str, chip: str) -> dict:
    """用各颗处理器共用的脚本 ../tb/fpga.py（就是 make fpga-ecp5、fpga-ice40），再从 nextpnr 的日志里读出最慢的那条路。"""
    _, src, top, defs, _ = CORES[core]
    files = " ".join(rel(f) for f in COMMON + src)
    p = subprocess.run([sys.executable, "-B", "../tb/fpga.py", chip, "--files", files, f"--defs=-DCORE={top} {defs}", "--name", f"speed_{core}", "--seeds", str(SEEDS)],
                       cwd=HERE, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = p.stdout.decode("utf-8", "replace")
    if p.returncode not in (0, 3):
        raise RuntimeError(out[-1500:])
    used = {zh.strip(): int(n) for zh, n in re.findall(r"([^，：\n]+?) (\d+) / \d+", out.split("\n")[0])}
    if p.returncode == 3:
        return {"fits": False, "used": used, "why": re.search(r"放不下：(.*)", out).group(1)}
    m = re.search(r"最高频率：([\d.]+) MHz（\d+ 个种子：([\d.、]+)）", out)
    mhz = [float(x) for x in m.group(2).split("、")]
    logic = route = 0.0
    for seed in range(1, SEEDS + 1):                            # 中位数那个种子的最慢路径：逻辑多少、连线多少
        log = (HERE / f"build/{chip}_speed_{core}_s{seed}.log").read_text(encoding="utf-8")
        if round(float(re.findall(r"Max frequency for clock.*?: ([\d.]+) MHz", log)[-1]), 1) == float(m.group(1)):
            logic, route = map(float, re.findall(r"Critical path report for clock.*?\(posedge -> posedge\):.*?([\d.]+) ns logic, ([\d.]+) ns routing", log, re.S)[-1])
    return {"fits": True, "used": used, "median": float(m.group(1)), "mhz": mhz, "logic": logic, "route": route}


# ───────────────────────── sky130 ─────────────────────────
def memsize(core: str, words: int) -> dict:
    """存储器有 words 个字时，放进 ECP5-25 的最高频率。放不下就记成放不下。"""
    _, src, top, defs, _ = CORES[core]
    base = OUT / f"mem_{core}_{words}"
    files = " ".join(map(str, COMMON + src + [HERE / "speed_top.sv"]))
    sh(f'yosys -q -p "read_verilog -sv -DCORE={top} {defs} {files}; chparam -set WORDS {words} speed_top; synth_ecp5 -top speed_top -json {base}.json"')
    mhz, used = [], {}
    for seed in range(1, SEEDS + 1):
        p = subprocess.run(f"nextpnr-ecp5 --25k --package CABGA256 --speed 6 --lpf-allow-unconstrained --json {base}.json --freq 50 --timing-allow-fail --seed {seed}",
                           shell=True, cwd=HERE, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        log = p.stdout.decode("utf-8", "replace")
        used = {k: int(n) for k, n in re.findall(r"(\w+):\s+(\d+)/\s*\d+\s+\d+%", log)}
        f = re.findall(r"Max frequency for clock.*?: ([\d.]+) MHz", log)
        if p.returncode or not f:
            return {"fits": False, "used": used}
        mhz.append(float(f[-1]))
    return {"fits": True, "median": sorted(mhz)[len(mhz) // 2], "mhz": mhz, "used": {k: v for k, v in used.items() if v}}


TABLE = """@core = cpu/common/alu_pkg.sv cpu/common/rv_pkg.sv cpu/common/alu.sv cpu/common/regfile.sv cpu/common/decoder.sv cpu/common/lsu.sv
pipe_brid | synth_top | @core cpu/pipe/alt/core_pipe__brid.sv cpu/tb/synth_top.sv | -DCORE=core_pipe | 五级流水，分支在 ID 判定
pipe_naive | synth_top | @core cpu/pipe/build/speed/core_pipe__naive.sv cpu/tb/synth_top.sv | -DCORE=core_pipe | 朴素流水线
"""


def netlist(core: str) -> dict:
    """用全书统一的脚本综合（配方 speed：图快），返回面积和网表的位置。"""
    name = CORES[core][4]
    extra = ""
    if name in ("pipe_brid", "pipe_naive"):
        t = OUT / "designs.txt"
        t.write_text(TABLE, encoding="utf-8")
        extra = f"--table {t}"
    s = json.loads(sh(f"python3 -B {ROOT}/tools/asic.py synth {name} --recipe speed {extra} --json").strip().split("\n")[-1])
    return {"area": round(s["area"]), "kge": round(s["kge"], 1), "ffs": s["n_ff"], "cells": s["n_cells"], "verilog": s["verilog"]}


def mem_lib(tmem: float) -> str:
    """一个只在时序分析里存在的存储器：地址进来，过 tmem 纳秒，数据出去。"""
    pins = " ".join(f"A[{i}]" for i in range(32))
    return f"""library(memlib) {{
  delay_model : table_lookup; time_unit : "1ns"; voltage_unit : "1V"; current_unit : "1mA"; capacitive_load_unit(1, pf); pulling_resistance_unit : "1kohm";
  nom_voltage : 1.8; nom_temperature : 25; nom_process : 1; input_threshold_pct_rise : 50; input_threshold_pct_fall : 50; output_threshold_pct_rise : 50;
  output_threshold_pct_fall : 50; slew_lower_threshold_pct_rise : 20; slew_lower_threshold_pct_fall : 20; slew_upper_threshold_pct_rise : 80; slew_upper_threshold_pct_fall : 80;
  type(b32) {{ base_type : array; data_type : bit; bit_width : 32; bit_from : 31; bit_to : 0; downto : true; }}
  cell(MEMREAD) {{ area : 0;
    bus(A) {{ bus_type : b32; direction : input; capacitance : 0.005; }}
    bus(Q) {{ bus_type : b32; direction : output; max_capacitance : 1;
      timing() {{ related_pin : "{pins}"; timing_type : combinational; timing_sense : non_unate;
        cell_rise(scalar) {{ values("{tmem}"); }} cell_fall(scalar) {{ values("{tmem}"); }} rise_transition(scalar) {{ values("0.1"); }} fall_transition(scalar) {{ values("0.1"); }} }} }} }}
}}
"""


WRAP2 = """module wrap (input clk, input rst, output [31:0] waddr, output [31:0] wdata, output [3:0] wstrb, output halt, output illegal, output re);
  wire [31:0] ia, id, da, dd;
  synth_top u (.clk(clk), .rst(rst), .imem_addr(ia), .imem_rdata(id), .dmem_addr(da), .dmem_re(re), .dmem_wdata(wdata), .dmem_wstrb(wstrb), .dmem_rdata(dd), .halt(halt), .illegal(illegal));
  MEMREAD imem (.A(ia), .Q(id));
  MEMREAD dmem (.A(da), .Q(dd));
  assign waddr = da;
endmodule
"""
WRAP1 = """module wrap (input clk, input rst, output [31:0] waddr, output [31:0] wdata, output [3:0] wstrb, output halt, output illegal);
  wire [31:0] a, d; wire v;
  synth_top u (.clk(clk), .rst(rst), .mem_valid(v), .mem_ready(v), .mem_addr(a), .mem_wdata(wdata), .mem_wstrb(wstrb), .mem_rdata(d), .halt(halt), .illegal(illegal));
  MEMREAD mem (.A(a), .Q(d));
  assign waddr = a;
endmodule
"""


def sta(core: str, net: str, tmem: float) -> dict:
    """处理器的网表 + 两个假想的存储器，交给 OpenSTA：时钟先放到很宽，看最慢的路用掉多少，就是最短的周期。"""
    p, tag = pdks.get("sky130"), OUT / f"sta_{core}_{tmem:g}"
    tag.with_suffix(".lib").write_text(mem_lib(tmem), encoding="utf-8")
    tag.with_suffix(".v").write_text(WRAP1 if "ONE_PORT" in CORES[core][3] else WRAP2, encoding="utf-8")
    cell, pin = p["drive"]
    tag.with_suffix(".tcl").write_text("\n".join([
        f"read_liberty {pdks.corner_file(p, 'tt')}", f"read_liberty {tag}.lib", f"read_verilog {ROOT / net}", f"read_verilog {tag}.v", "link_design wrap",
        "create_clock -name clk -period 100 [get_ports clk]", "set_input_delay 0 -clock clk [get_ports rst]", f"set_driving_cell -lib_cell {cell} -pin {pin} [get_ports rst]",
        "set_output_delay 0 -clock clk [all_outputs]", "set_load 0.005 [all_outputs]",
        f"report_checks -path_delay max -format json -digits 6 > {tag}.json"]) + "\n", encoding="utf-8")
    sh(f"{ROOT}/.tools/opensta/bin/sta -no_splash -no_init -exit {tag}.tcl")
    c = json.loads(Path(f"{tag}.json").read_text(encoding="utf-8"))["checks"][0]
    pts, at_mem = c["source_path"], []
    for a, b in zip(pts, pts[1:]):                              # 路径经过了几次存储器
        if a["instance"] == b["instance"] and a["instance"] in ("imem", "dmem", "mem"):
            at_mem.append(a["instance"])
    return {"period": round(100 - c["slack"] * 1e9, 3), "mem": at_mem, "levels": sum(1 for q in pts if q.get("capacitance") is not None) - 1 - len(at_mem),
            "from": c["startpoint"], "to": c["endpoint"]}


# ───────────────────────── 汇总 ─────────────────────────
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="?", default="all", choices=["all", "cycles", "fpga", "memsize", "sky130", "sweep"])
    ap.add_argument("--cores", default="single,multi,naive,pipe,brid")
    ap.add_argument("--tmem", type=float, default=2.0, help="sky130：存储器读出要多少纳秒")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    text = (HERE / "core_pipe.sv").read_text(encoding="utf-8")     # 朴素的那一份：同一个文件，三个开关的默认值改成 0
    for name in ("FORWARD", "STALL", "FLUSH"):
        text, n = re.subn(rf"(parameter bit\s+{name}\s*=\s*)1'b1", r"\g<1>1'b0", text)
        assert n == 1, name
    CORES["naive"][1][0].write_text(text, encoding="utf-8")
    st = Store(a.fresh)
    names = [c for c in a.cores.split(",") if all(f.exists() for f in CORES[c][1])]
    gone = [CORES[c][0] for c in a.cores.split(",") if c not in names]
    tb = [ROOT / "cpu/tb/machine.sv", ROOT / "cpu/tb/tb_cpu.sv", *sorted((HERE / "prog").glob("*.s")), *sorted((ROOT / "cpu/prog").glob("*.s"))]
    res: dict = {"missing": gone, "tmem": a.tmem, "cores": {c: {"label": CORES[c][0]} for c in names}}

    def src(c: str) -> list[Path]:
        return COMMON + CORES[c][1]
    if a.what in ("all", "cycles"):
        for c in names:
            if c == "naive":
                continue
            res["cores"][c]["cycles"] = st.get(f"cycles {c}", src(c) + tb, lambda c=c: cycles(c))
    if a.what in ("all", "fpga"):
        jobs = [(c, chip) for chip in FPGA for c in names]
        with ThreadPoolExecutor(1) as pool:                     # fpga.py 自己已经把几颗种子一起跑了
            for (c, chip), r in zip(jobs, pool.map(lambda j: st.get(f"fpga {j}", src(j[0]) + [ROOT / "cpu/tb/depth_top.sv"], lambda: fpga(*j)), jobs)):
                res["cores"][c][chip] = r
    if a.what == "memsize":
        jobs = [(c, w) for c in names for w in SIZES.get(c, ())]
        with ThreadPoolExecutor(JOBS) as pool:
            for (c, w), r in zip(jobs, pool.map(lambda j: st.get(f"mem {j}", src(j[0]) + [HERE / "speed_top.sv"], lambda: memsize(*j)), jobs)):
                res["cores"][c].setdefault("memsize", {})[str(w)] = r
    if a.what in ("all", "sky130", "sweep"):
        for c in names:
            files = src(c) + [ROOT / "cpu/tb/synth_top.sv", ROOT / "tools/asic.py"]
            net = st.get(f"net {c}", files, lambda c=c: netlist(c))
            if not (ROOT / net["verilog"]).exists():
                net = netlist(c)
            ts = [0, 1, 2, 3, 4, 5, 6] if a.what == "sweep" else [a.tmem]
            res["cores"][c]["sky130"] = {**net, "sta": {f"{t:g}": st.get(f"sta {c} {t}", files, lambda c=c, t=t: sta(c, net["verilog"], t)) for t in ts}}
    if a.json:
        print(json.dumps(res, ensure_ascii=False))
        return 0
    show(res, a.what)
    return 0


def show(res: dict, what: str) -> None:
    cores = res["cores"]

    def grid(rows: list[list[str]]) -> None:
        def wide(s: str) -> int:
            return sum(2 if ord(ch) > 0x2e80 else 1 for ch in s)
        w = [max(wide(r[k]) for r in rows) for k in range(len(rows[0]))]
        for r in rows:
            print("  ".join(r[k] + " " * (w[k] - wide(r[k])) if k == 0 else " " * (w[k] - wide(r[k])) + r[k] for k in range(len(r))).rstrip())
    if what in ("all", "cycles"):
        print("周期数")
        ran = [v for v in cores.values() if "cycles" in v]
        first = ran[0]["cycles"]
        grid([["程序", "指令"] + [v["label"] for v in ran]]
             + [[("官方测试 41 个" if p == "official" else p), f"{first[p][1]:,}"] + [f"{v['cycles'][p][0]:,}" for v in ran] for p in first])
    if what in ("all", "fpga"):
        for chip, label in FPGA.items():
            print(f"{label}（处理器 + 64 个字的存储器，{SEEDS} 个布局种子）")
            keys = [k for k in ("逻辑单元", "查找表", "触发器", "LUT RAM", "块 RAM") if any(v[chip]["used"].get(k) for v in cores.values())]
            rows = [["处理器", "最高频率", "范围", "最慢的路：逻辑 + 连线"] + keys]
            for v in cores.values():
                r = v[chip]
                rows.append([v["label"], *((f"{r['median']:.1f} MHz", f"{min(r['mhz']):.1f} – {max(r['mhz']):.1f}", f"{r['logic']:.1f} + {r['route']:.1f} ns") if r["fits"] else ("放不下", "—", "—")),
                             *(f"{r['used'].get(k, 0):,}" for k in keys)])
            grid(rows)
    if what == "memsize":
        print(f"ECP5-25：存储器有多少个字，最高频率（{SEEDS} 个布局种子的中位数）")
        ws = sorted({int(w) for v in cores.values() for w in v.get("memsize", {})})
        cell = lambda r: "—" if r is None else f"{r['median']:.1f} MHz" if r["fits"] else "放不下"
        grid([["处理器"] + [str(w) for w in ws]] + [[v["label"]] + [cell(v["memsize"].get(str(w))) for w in ws] for v in cores.values() if "memsize" in v])
    if what in ("all", "sky130", "sweep"):
        ts = list(next(iter(cores.values()))["sky130"]["sta"])
        print("sky130 标准单元（典型角，没有算连线和时钟树）：最短的时钟周期，存储器读出要 T 纳秒")
        grid([["处理器", "面积 µm²", "千门当量"] + [f"T = {t}" for t in ts]] + [[v["label"], f"{v['sky130']['area']:,}", f"{v['sky130']['kge']}"]
                                                                       + [f"{v['sky130']['sta'][t]['period']:.2f} ns" for t in ts] for v in cores.values()])
    if res["missing"]:
        print("还没有写好、所以空着的：" + "、".join(res["missing"]))


if __name__ == "__main__":
    sys.exit(main())

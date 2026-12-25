#!/usr/bin/env python3
"""每颗核能跑多快、有多大（make hardware 调用）。

用法：python3 -B hw.py [核的名字 …] [--status] [--fresh] [--jobs 2]
  不写名字就是全部七颗。--status 只看哪些已经量过。--fresh 不看 results/hardware.json，重新量。
量齐的核记在 results/hardware.json 里，跟着课程走：RTL、外壳和量法都没有变，就直接用它，不必重新等一两个小时。
两种做法，各量一遍：
  ECP5     Yosys 综合，nextpnr 布局布线，放进 ECP5-25（速度等级 6）：最高频率取几个种子的中位数。小核和宽核连着 64 个字的存储器，
           core_sys 连着自己的 cache。乱序核放不进 ECP5-25，用大一号的 ECP5-85；双发射两块都放一次，看换芯片差多少。
           乱序核的线特别挤，nextpnr 默认的布线器（router1）一个多小时也布不完，换成 router2，一两分钟
  sky130   综合成标准单元（tools/asic.py，配方 speed），再用 OpenSTA 算最短的时钟周期（典型角，没有算连线和时钟树）。
           存储器不在网表里，换成一个假想的单元，读出要 T 纳秒：小核和宽核一收到地址就开始读，当个周期给数据；
           core_sys 的 RAM 在时钟沿开始读。T 取 2，另外算 1 和 4，看结论会不会变
要跑很久：在一台不忙的电脑上，全部七颗大约一两个小时。每完成一项就存一项，中途停下，再运行会接着做。
别的章已经量过的，直接用它们存下来的结果（cpu/pipe/build/speed.json、cpu/dual/build/cost.json、cpu/ooo/build/cost.json、
cpu/sys/results/hardware.json）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

import gauge as g

sys.path.insert(0, str(g.ROOT / "tools"))
import pdks  # noqa: E402

OUT, SNAP = g.OUT / "hw", g.HERE / "results/hardware.json"
READ_NS = (2, 1, 4)                                        # 存储器读出要多久；第一个是正文用的
SEEDS = {"dual": 5}                                        # 双发射那一章用了 5 个种子，别的都是 3 个
PNR = ["nextpnr-ecp5", "--25k", "--package", "CABGA256", "--speed", "6", "--lpf-allow-unconstrained", "--freq", "50", "--timing-allow-fail"]
BIG = [{"--25k": "--85k", "CABGA256": "CABGA381"}.get(x, x) for x in PNR]            # 大一号的芯片
PLACE = {"dual85": BIG, "ooo": [*BIG, "--router", "router2"]}                         # 别的核都用 PNR
DESIGN = {"single": "core_single", "multi": "core_multi", "pipe": "core_pipe", "trap": "core_trap", "dual": "core_dual", "ooo": "ooo_perf", "sys": "core_sys_macro"}


class Missing(RuntimeError):
    """还没有量。"""


def refuse():
    raise Missing


# ───────────────────────── ECP5 ─────────────────────────
def top_of(core: str) -> tuple[list[Path], list[str], Path]:
    """源文件、宏、外壳"""
    core = "dual" if core == "dual85" else core
    _, folder, top, _, _ = g.CORES[core]
    shell = {"dual": g.CPU / "dual/tb/depth_top.sv", "ooo": g.CPU / "ooo/fpga/depth_top.sv"}.get(core, g.CPU / "tb/depth_top.sv")
    defs = [f"-DCORE={top}"] + (["-DONE_PORT"] if core == "multi" else []) + (["-DTRAPS"] if core == "trap" else [])
    return g.makefile_rtl(folder), defs, shell


def borrowed_ecp5(core: str) -> dict | None:
    """别的章量过吗？钥匙是它们自己算的：源文件变过，就当作没有。"""
    try:
        if core in ("ooo", "dual85"):                      # 双发射那颗再放一次，这样知道换芯片差多少
            m, name = g.load("cpu/ooo/cost.py", "ooo_cost"), "ooo" if core == "ooo" else "dual"
            files = [*(m.FILES if core == "ooo" else m.DUAL), "fpga/fpga.py", "../tb/fpga.py", "fpga/depth_top.sv" if core == "ooo" else "../dual/tb/depth_top.sv"]
            h = hashlib.sha256((g.ROOT / ".tools/oss-cad-suite/VERSION").read_bytes() + f"fpga {name}".encode() + m.CMOS.encode())
            for f in files:
                h.update((m.HERE / f).read_bytes())
            return {**json.loads((m.HERE / "build/cost.json").read_text(encoding="utf-8"))[h.hexdigest()[:20]], "from": "cpu/ooo/cost.py"}
        if core in ("single", "multi", "pipe"):
            m = g.load("cpu/pipe/speed.py", "pipe_speed")
            r = m.Store(False).get(f"fpga {(core, 'ecp5')}", m.COMMON + m.CORES[core][1] + [g.ROOT / "cpu/tb/depth_top.sv"], refuse)
            return {"mhz": r["median"], "all": r["mhz"], "lut": r["used"]["查找表"], "ff": r["used"]["触发器"], "from": "cpu/pipe/speed.py"}
        if core == "dual":
            r = g.load("cpu/dual/cost.py", "dual_cost").Store(False).get("fpga 1", refuse)
            return {**r, "from": "cpu/dual/cost.py"}
        if core == "sys":
            rows = json.loads((g.SYS / "results/hardware.json").read_text(encoding="utf-8"))
            e = next(r for r in rows if r["step"] == "完整")["ecp5"]
            return {"mhz": e["mhz"], "all": e["mhz_all"], "lut": e["lut"], "ff": e["ff"], "bram": e["bram"], "dsp": e["dsp"], "from": "cpu/sys/results/hardware.json"}
    except (Missing, OSError, KeyError, StopIteration):
        pass
    return None


def ecp5(core: str, only_cached: bool = False) -> dict:
    hit = borrowed_ecp5(core)
    if hit:
        return hit
    if core == "sys":
        key = "ecp5 " + g.digest(core, PNR, *sorted(g.SYS_RTL.glob("*.sv")), g.SYS / "tb/synth_sys.sv")

        def run():
            r = g.flow.ecp5("full")
            return {"mhz": r["mhz"], "all": r["mhz_all"], "lut": r["lut"], "ff": r["ff"], "bram": r["bram"], "dsp": r["dsp"]}
        return g.STORE.get(key, refuse if only_cached else run)
    files, defs, shell = top_of(core)
    seeds, pnr = SEEDS.get(core, 3), PLACE.get(core, PNR)
    key = "ecp5 " + g.digest(core, defs, pnr, seeds, *files, shell, g.ROOT / ".tools/oss-cad-suite/VERSION")

    def run():
        OUT.mkdir(parents=True, exist_ok=True)
        base, here, names = OUT / f"ecp5_{core}", g.HERE, files
        if core in PLACE:                                  # 目录和文件的写法跟 cpu/ooo/cost.py 一样：Yosys 拿它们起名字，名字变了，布局的结果就会变
            here, names = g.CPU / "ooo", [os.path.relpath(f, g.CPU / "ooo") for f in files]
        g.sh(["yosys", "-q", "-p", f"read_verilog -sv {' '.join(defs)} {' '.join(map(str, [*names, shell]))}; synth_ecp5 -top depth_top -json {base}.json"], here)

        def place(seed: int) -> tuple[float, dict]:
            log = g.sh([*pnr, "--json", f"{base}.json", "--seed", str(seed)])
            base.with_name(f"{base.name}_s{seed}.log").write_text(log, encoding="utf-8")
            used = {k: int(n) for k, n in re.findall(r"(\w+):\s+(\d+)/\s*\d+\s+\d+%", log)}
            return float(re.findall(r"Max frequency for clock.*?: ([\d.]+) MHz", log)[-1]), used
        got = g.each(place, list(range(1, seeds + 1)))
        mhz, used = sorted(f for f, _ in got), got[0][1]
        return {"mhz": round(mhz[len(mhz) // 2], 1), "all": [round(f, 1) for f in mhz], "lut": used.get("TRELLIS_COMB", 0), "ff": used.get("TRELLIS_FF", 0), "bram": used.get("DP16KD", 0), "dsp": used.get("MULT18X18D", 0)}
    return g.STORE.get(key, refuse if only_cached else run)


# ───────────────────────── sky130 ─────────────────────────
def liberty(ns: float) -> str:
    """两个假想存储器的说明书。MEMREAD：地址进来，过 ns 纳秒，数据出去。RAMSYNC：时钟沿之后 ns 纳秒，数据出去；输入要在时钟沿之前 0.1 ns 到
    （OpenRAM 给 sky130 做的 1 KiB 宏，说明书上的建立时间就是这么多）。"""
    def bus(name: str, width: int) -> str:
        return f"type(b{width}) {{ base_type : array; data_type : bit; bit_width : {width}; bit_from : {width - 1}; bit_to : 0; downto : true; }}"

    def arc(kind: str, pin: str) -> str:
        return (f'timing() {{ related_pin : "{pin}"; timing_type : {kind}; cell_rise(scalar) {{ values("{ns}"); }} cell_fall(scalar) {{ values("{ns}"); }} '
                'rise_transition(scalar) { values("0.1"); } fall_transition(scalar) { values("0.1"); } }')

    def inbus(name: str, width: int) -> str:
        return (f'bus({name}) {{ bus_type : b{width}; direction : input; capacitance : 0.005; timing() {{ related_pin : "CK"; timing_type : setup_rising; '
                'rise_constraint(scalar) { values("0.1"); } fall_constraint(scalar) { values("0.1"); } } }')
    pins = " ".join(f"A[{i}]" for i in range(32))
    return "\n".join([
        "library(memlib) {", '  delay_model : table_lookup; time_unit : "1ns"; voltage_unit : "1V"; current_unit : "1mA"; capacitive_load_unit(1, pf); pulling_resistance_unit : "1kohm";',
        "  nom_voltage : 1.8; nom_temperature : 25; nom_process : 1; input_threshold_pct_rise : 50; input_threshold_pct_fall : 50; output_threshold_pct_rise : 50; output_threshold_pct_fall : 50;",
        "  slew_lower_threshold_pct_rise : 20; slew_lower_threshold_pct_fall : 20; slew_upper_threshold_pct_rise : 80; slew_upper_threshold_pct_fall : 80;",
        *(f"  {bus('', w)}" for w in (8, 16, 32, 64)),
        "  cell(MEMREAD) { area : 0; bus(A) { bus_type : b32; direction : input; capacitance : 0.005; }",
        f"    bus(Q) {{ bus_type : b32; direction : output; max_capacitance : 1; {arc('combinational', pins)} }} }}",
        "  cell(RAMSYNC) { area : 0; pin(CK) { direction : input; clock : true; capacitance : 0.005; }",
        *(f"    {inbus(n, w)}" for n, w in (("RA", 16), ("WA", 16), ("WE", 8), ("D", 64))),
        f"    bus(Q) {{ bus_type : b64; direction : output; max_capacitance : 1; {arc('rising_edge', 'CK')} }} }}", "}", ""])


IRQ = "input irq_software, input irq_timer, input irq_external, input [63:0] mtime, "
IRQS = ", .irq_software(irq_software), .irq_timer(irq_timer), .irq_external(irq_external), .mtime(mtime)"
COMMON_OUT = "output [31:0] waddr, output [31:0] wdata, output [3:0] wstrb, output halt, output illegal"


def wrapper(core: str) -> str:
    """网表外面套一层，把假想的存储器接上。只许有例化和连线。"""
    if core == "multi":
        return f"""module wrap (input clk, input rst, {COMMON_OUT});
  wire [31:0] a, d; wire v;
  synth_top u (.clk(clk), .rst(rst), .mem_valid(v), .mem_ready(v), .mem_addr(a), .mem_wdata(wdata), .mem_wstrb(wstrb), .mem_rdata(d), .halt(halt), .illegal(illegal));
  MEMREAD mem (.A(a), .Q(d));
  assign waddr = a;
endmodule
"""
    if core in ("single", "pipe", "trap"):
        return f"""module wrap (input clk, input rst, {IRQ if core == "trap" else ""}{COMMON_OUT}, output re);
  wire [31:0] ia, id, da, dd;
  synth_top u (.clk(clk), .rst(rst), .imem_addr(ia), .imem_rdata(id), .dmem_addr(da), .dmem_re(re), .dmem_wdata(wdata), .dmem_wstrb(wstrb), .dmem_rdata(dd), .halt(halt), .illegal(illegal){IRQS if core == "trap" else ""});
  MEMREAD imem (.A(ia), .Q(id));
  MEMREAD dmem (.A(da), .Q(dd));
  assign waddr = da;
endmodule
"""
    two = "  MEMREAD imem0 (.A(ia), .Q(id[31:0]));\n  MEMREAD imem1 (.A(ia), .Q(id[63:32]));\n  MEMREAD dmem (.A(da), .Q(dd));\n  assign waddr = da;\nendmodule\n"
    if core == "dual":
        return f"""module wrap (input clk, input rst, {IRQ}{COMMON_OUT}, output re);
  wire [31:0] ia, da, dd; wire [63:0] id;
  core_dual u (.clk(clk), .rst(rst), .imem_addr(ia), .imem_rdata(id), .dmem_addr(da), .dmem_re(re), .dmem_wdata(wdata), .dmem_wstrb(wstrb), .dmem_rdata(dd), .dmem_ready(1'b1), .halt(halt), .illegal(illegal){IRQS});
""" + two
    if core == "ooo":                                       # 收下请求的当个周期就回信：回信有效 = 请求有效，而且不是写
        return f"""module wrap (input clk, input rst, {IRQ}{COMMON_OUT}, output re);
  wire [31:0] ia, da, dd; wire [63:0] id; wire v, w, rv; wire [3:0] no;
  core_ooo u (.clk(clk), .rst(rst), .imem_addr(ia), .imem_rdata(id), .dreq_valid(v), .dreq_we(w), .dreq_addr(da), .dreq_wdata(wdata), .dreq_wstrb(wstrb), .dreq_id(no), .dreq_ready(1'b1),
    .dresp_valid(rv), .dresp_id(no), .dresp_data(dd), .halt(halt), .illegal(illegal){IRQS});
  sky130_fd_sc_hd__and2b_1 answer (.A_N(w), .B(v), .X(rv));
  assign re = rv;
""" + two
    return ""                                              # core_sys：RAM 已经在网表里，直接分析它自己


def netlist(core: str, only_cached: bool = False) -> dict:
    """综合成 sky130：面积和网表。tools/asic.py 自己有缓存，这里只再记一份摘要。"""
    d = pdks_design(core)
    key = "net " + g.digest(core, *d, g.ROOT / "tools/asic.py", g.ROOT / ".tools/oss-cad-suite/VERSION")

    def run():
        out = g.sh([sys.executable, "-B", str(g.ROOT / "tools/asic.py"), "synth", DESIGN[core], "--recipe", "speed", "--table", str(g.HERE / "designs.txt"), "--json"], g.ROOT)
        s = json.loads(out.strip().split("\n")[-1])
        return {"kge": round(s["kge"], 2), "area": round(s["area"]), "ff": s["n_ff"], "verilog": s["verilog"]}
    r = g.STORE.get(key, refuse if only_cached else run)
    if not only_cached and not (g.ROOT / r["verilog"]).exists():
        run()
    return r


def pdks_design(core: str) -> list[Path]:
    """登记表里那一行的源文件"""
    asic = g.load("tools/asic.py", "asic_tool")
    return asic.designs(g.HERE / "designs.txt")[DESIGN[core]].paths("sky130")


def period(core: str, ns: float, only_cached: bool = False) -> dict:
    """OpenSTA：时钟先放到很宽，看最慢的那条路用掉多少，就是最短的周期（纳秒）。"""
    net = netlist(core, only_cached)
    key = "sta " + g.digest(core, ns, wrapper(core), liberty(ns), *pdks_design(core), g.ROOT / "tools/asic.py", g.ROOT / ".tools/oss-cad-suite/VERSION")

    def run():
        OUT.mkdir(parents=True, exist_ok=True)
        p, tag = pdks.get("sky130"), OUT / f"sta_{core}_{ns:g}"
        cell, pin = p["drive"]
        tag.with_suffix(".lib").write_text(liberty(ns), encoding="utf-8")
        tag.with_suffix(".v").write_text(wrapper(core), encoding="utf-8")
        top = "wrap" if wrapper(core) else "core_sys"
        tag.with_suffix(".tcl").write_text("\n".join([
            f"read_liberty {pdks.corner_file(p, 'tt')}", f"read_liberty {tag}.lib", f"read_verilog {g.ROOT / net['verilog']}", *([f"read_verilog {tag}.v"] if wrapper(core) else []), f"link_design {top}",
            "create_clock -name clk -period 100 [get_ports clk]", "set_input_delay 0 -clock clk [all_inputs -no_clocks]", f"set_driving_cell -lib_cell {cell} -pin {pin} [all_inputs -no_clocks]",
            "set_output_delay 0 -clock clk [all_outputs]", "set_load 0.005 [all_outputs]", f"report_checks -path_delay max -format json -digits 6 > {tag}.json"]) + "\n", encoding="utf-8")
        log = g.sh([str(g.ROOT / ".tools/opensta/bin/sta"), "-no_splash", "-no_init", "-exit", f"{tag}.tcl"])
        data = json.loads(Path(f"{tag}.json").read_text(encoding="utf-8"))
        c = data["checks"][0]
        pts = c["source_path"]
        at = [a["instance"] for a, b in zip(pts, pts[1:]) if a["instance"] == b["instance"] and re.fullmatch(r"(imem\d?|dmem|mem|.*u_macro.*)", a["instance"])]
        return {"ns": round(100 - c["slack"] * 1e9, 3), "through": at, "from": c["startpoint"], "to": c["endpoint"], "log": log[-300:]}
    return g.STORE.get(key, refuse if only_cached else run)


def sky130(core: str, only_cached: bool = False) -> dict:
    n = netlist(core, only_cached)
    r = {**n, "period": {f"{t}": period(core, t, only_cached)["ns"] for t in READ_NS}, "mhz": 1000 / period(core, READ_NS[0], only_cached)["ns"]}
    if core == "sys":
        # 面积听 cpu/sys 那张表的：那里 64 个字以上的存储器一律只报位数。这里为了算时序换上了假想的宏单元，两张 128 × 1 的 LRU 表
        # 没有一起换，被拆成了 256 个触发器，会多算三千多门。没有那张表就用自己的
        try:
            rows = json.loads((g.SYS / "results/hardware.json").read_text(encoding="utf-8"))
            r["kge"] = round(next(x for x in rows if x["step"] == "完整")["sky130"]["kge"], 2)
        except (OSError, KeyError, StopIteration):
            pass
    return r


# ───────────────────────── 汇总 ─────────────────────────
def ram_bits() -> int:
    """core_sys 的 cache 和预测器用了多少位 RAM（别的核没有成块的 RAM）。照 rtl/ 里的写法算，和 cpu/sys/results/hardware.txt 里的一样：
    数据 2 × 4 KiB；tag 每行多一位有效、一位脏；两块 cache 各 128 组，每组一位 LRU；BTB 256 项，每项 57 位；两位计数器 1024 个。"""
    tag = 32 - 2 - 2 - 7                                   # 地址 32 位，减去字节 2 位、字 2 位、组号 7 位
    return 2 * 4096 * 8 + 256 * (tag + 1) + 256 * (tag + 2) + 2 * 128 + 256 * (30 - 8 + 35) + 1024 * 2


def snapshot_key(core: str) -> str:
    """这颗核的 RTL、外壳和量法。工具的版本不算在内：换了版本，数字会差一点，可是仍然能看。"""
    if core == "sys":
        parts = [*sorted(g.SYS_RTL.glob("*.sv")), g.SYS / "tb/synth_sys.sv"]
    else:
        files, defs, shell = top_of(core)
        parts = [*files, defs, shell]
    return g.digest(core, READ_NS, SEEDS.get(core, 3), PLACE.get(core, PNR), *parts, *pdks_design(core), wrapper(core), liberty(2))


def snapshot(core: str) -> dict | None:
    try:
        r = json.loads(SNAP.read_text(encoding="utf-8"))[core]
    except (OSError, KeyError, ValueError):
        return None
    return r["data"] if r["key"] == snapshot_key(core) else None


def keep(core: str) -> None:
    """这颗核量齐了：记进 results/hardware.json。"""
    try:
        data = need(core, False)
    except Missing:
        return
    old = json.loads(SNAP.read_text(encoding="utf-8")) if SNAP.exists() else {}
    old[core] = {"key": snapshot_key(core), "tools": (g.ROOT / ".tools/oss-cad-suite/VERSION").read_text(encoding="utf-8").strip(), "data": data}
    SNAP.parent.mkdir(exist_ok=True)
    SNAP.write_text(json.dumps({c: old[c] for c in g.CORES if c in old}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def need(core: str, stored: bool = True) -> dict:
    """已经量过的硬件数字；有一项没有就抛 Missing，说清楚缺什么、用哪条命令去量。"""
    if stored and (hit := snapshot(core)):
        return hit
    out, lack = {}, []
    for name, f in (("ecp5", ecp5), ("sky130", sky130), *([("ecp5_85", lambda c, cached: ecp5("dual85", cached))] if core == "dual" else [])):
        try:
            out[name] = f(core, True)
        except Missing:
            lack.append({"ecp5": "ECP5 的频率", "sky130": "sky130 的面积和频率", "ecp5_85": "ECP5-85 的频率"}[name])
    if lack:
        raise Missing(f"{g.zh(core)}（{core}）：{'、'.join(lack)}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cores", nargs="*", choices=[*g.CORES, []])
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--jobs", type=int, default=g.JOBS)
    a = ap.parse_args()
    g.JOBS = a.jobs
    missing = 0
    for core in a.cores or list(g.CORES):
        hit = None if a.fresh else snapshot(core)
        for name, f in (("ECP5", ecp5), ("sky130", sky130), *([("ECP5-85", lambda c, cached: ecp5("dual85", cached))] if core == "dual" else [])):
            t0 = time.time()
            try:
                r = hit[{"ECP5": "ecp5", "sky130": "sky130", "ECP5-85": "ecp5_85"}[name]] if hit else f(core, a.status)
            except Missing:
                missing += 1
                print(f"  —   {g.zh(core):<10} {name}：还没有量", flush=True)
                continue
            what = f"{r['mhz']:.1f} MHz（{len(r['all'])} 个种子：{'、'.join(f'{x:.1f}' for x in r['all'])}），查找表 {r['lut']}，触发器 {r['ff']}" if name.startswith("ECP5") else \
                f"{r['kge']:.1f} 千门，读出 " + "、".join(f"{t} ns 时周期 {p:.2f} ns" for t, p in r["period"].items())
            print(f"  ok  {g.zh(core):<10} {name}：{what}" + (f"   （{time.time() - t0:.0f} 秒）" if time.time() - t0 > 5 else ""), flush=True)
        if not a.status:
            keep(core)
    if missing:
        print(f"还差 {missing} 项。去量：make hardware")
    return 0


if __name__ == "__main__":
    sys.exit(main())

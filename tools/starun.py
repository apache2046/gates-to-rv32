#!/usr/bin/env python3
"""starun —— 用 OpenSTA 做静态时序分析，把报告整理成几行：余量、最慢的路径（起点终点换成 RTL 里的名字）、前几条路径。

用法：python3 tools/starun.py NETLIST.v --top core_top --period 10 [--pdk sky130|ics55] [--corner tt|ss|ff]
                              [--rtl "a.sv b.sv"] [--in-delay 0] [--paths 8] [--detail] [--hold] [--raw] [--json]
    NETLIST.v   Yosys 写出的门级网表（asic/Makefile 的 make synth 会写）
    --rtl       RTL 源文件：用来把 dut.mem_wb[348] 这种压平的结构体位翻译成 mem_wb.rd[2]（tools/svstruct.py）
    --in-delay  输入端口在时钟沿之后多久到（ns），默认 0：当外面是理想的寄存器
    --paths     列出余量最小的几个终点（每个终点一条路径）
    --detail    把最慢的路径一级一级列出来
    --hold      再做保持时间检查（最短路径）
    --raw       最后附上 OpenSTA 自己的报告原文（最慢的那条路径；设计里有锁存器时，是借时间最多的那个锁存器）
设计里有锁存器时，另外报告每个锁存器借了多少时间。约束在 asic/core.sdc。OpenSTA 用 python3 tools/build_sta.py 编译安装。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pdks
from svstruct import Structs

ROOT = Path(__file__).resolve().parents[1]
STA = ROOT / ".tools" / "opensta" / "bin" / "sta"
SDC = ROOT / "asic" / "core.sdc"
DRIVE = {"sky130": ("sky130_fd_sc_hd__inv_2", "Y"), "ics55": ("INVX2_9TSVT", "Y")}


def opt(argv: list[str], name: str, default: str = "") -> str:
    return argv[argv.index(name) + 1] if name in argv else default


def run_sta(netlist: Path, top: str, p: dict, corner: str, period: float, in_delay: float, paths: int, hold: bool) -> Path:
    out = netlist.with_name(netlist.stem + f"_sta_{corner}")
    out.mkdir(exist_ok=True)
    cell, pin = DRIVE[p["key"]]
    tcl = [f"set PERIOD {period}", f"set IN_DELAY {in_delay}", f"set DRIVE_CELL {cell}", f"set DRIVE_PIN {pin}", "set LOAD 0.02",
           f"read_liberty {pdks.corner_file(p, corner)}", f"read_verilog {netlist}", f"link_design {top}", f"source {SDC}",
           f"report_checks -path_delay max -group_path_count {paths} -endpoint_path_count 1 -format json -digits 6 > {out}/max.json",
           f"report_tns > {out}/tns.txt",
           f"set f [open {out}/regs.txt w]",
           "foreach r [all_registers] { foreach q [get_pins -of_objects $r -filter {direction == output}] {"
           " foreach n [get_nets -of_objects $q] { puts $f \"[get_full_name $r] [get_full_name $n]\" } } }",
           "close $f"]
    if hold:
        tcl.append(f"report_checks -path_delay min -group_path_count 3 -endpoint_path_count 1 -format json -digits 6 > {out}/min.json")
    # 设计里有锁存器时再出两份报告：到每个锁存器数据端的路径（看借了多少时间），和只看触发器、输出端口这些“硬”终点的路径
    for stale in ("latch.json", "maxff.json"):
        (out / stale).unlink(missing_ok=True)
    tcl += ["set latch_d [all_registers -level_sensitive -data_pins]",
            "if {[llength $latch_d] > 0} {",
            f"  report_checks -path_delay max -to $latch_d -group_path_count 4000 -endpoint_path_count 1 -format json -digits 6 > {out}/latch.json",
            f"  report_checks -path_delay max -to [concat [all_registers -edge_triggered -data_pins] [all_outputs]] -group_path_count {paths}"
            f" -endpoint_path_count 1 -format json -digits 6 > {out}/maxff.json",
            "}"]
    (out / "run.tcl").write_text("\n".join(tcl) + "\n")
    r = subprocess.run([str(STA), "-no_splash", "-no_init", "-exit", str(out / "run.tcl")], capture_output=True, text=True, timeout=1800)
    if r.returncode != 0 or not (out / "max.json").exists():
        sys.exit(f"OpenSTA 失败：\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
    return out


def stages(check: dict, p: dict) -> list[dict]:
    """数据路径上每个单元一行：单元类型、在这一级花了多少时间、到这里累计多少（ns）。"""
    pts = check.get("source_path", [])
    rows, prev = [], 0.0
    for k, pt in enumerate(pts):
        # 带 capacitance 的是驱动引脚（单元的输出、起点触发器的 Q），最后一个是终点的 D
        if pt.get("capacitance") is None and k != len(pts) - 1:
            continue
        t = pt["arrival"] * 1e9
        rows.append({"inst": pt["instance"], "cell": pdks.short_of(p, pt["cell"]), "pin": pt["pin"], "net": pt.get("net", ""),
                     "at": t, "delay": t - prev, "load_ff": (pt.get("capacitance") or 0.0) * 1e15})
        prev = t
    return rows


def main(argv: list[str]) -> int:
    files = [a for k, a in enumerate(argv)
             if not a.startswith("--") and (k == 0 or not argv[k - 1].startswith("--") or argv[k - 1] in ("--detail", "--hold", "--json", "--raw"))]
    if not files:
        print(__doc__)
        return 2
    if not STA.exists():
        print(f"没有找到 OpenSTA（{STA.relative_to(ROOT)}）。先运行：python3 tools/build_sta.py")
        return 1
    netlist = Path(files[0]).resolve()
    p = pdks.get(opt(argv, "--pdk", "sky130"))
    corner = opt(argv, "--corner", "tt")
    period = float(opt(argv, "--period", "10"))
    in_delay = float(opt(argv, "--in-delay", "0"))
    paths = int(opt(argv, "--paths", "8"))
    rtl = [Path(x) for x in opt(argv, "--rtl", "").split() if x.endswith((".sv", ".v"))]
    names = Structs(rtl) if rtl else None
    out = run_sta(netlist, opt(argv, "--top", "core_top"), p, corner, period, in_delay, paths, "--hold" in argv)

    regs = {}
    for line in (out / "regs.txt").read_text().splitlines():
        inst, _, net = line.partition(" ")
        regs.setdefault(inst, net)

    def rtl_name(pin: str, role: str) -> str:
        inst = pin.rsplit("/", 1)[0] if "/" in pin else pin
        if inst in regs:
            n = regs[inst]
            return names.decode(n) if names else n
        if "/" not in pin:
            return f"{'输入' if role == 'start' else '输出'}端口 {pin}"
        return pin

    checks = json.loads((out / "max.json").read_text()).get("checks", [])
    tns = float(re.search(r"([-\d.]+)\s*$", (out / "tns.txt").read_text().strip()).group(1))
    res = {"pdk": p["key"], "corner": corner, "period_ns": period, "in_delay_ns": in_delay, "tns_ns": tns, "paths": []}

    # ── 锁存器：数据在“开门”之后才到，就是在借下一段的时间。OpenSTA 把这种终点的余量记成 0（借得起），借不起才是负的 ──
    latch = None
    if (out / "latch.json").exists():
        def edge_after(kind: str, t: float) -> float:
            """t 之后最近的一个上升沿（kind = rise）或下降沿（fall）；时钟占空比 50%，上升沿在 0、T、2T…"""
            first = 0.0 if kind == "rise" else period / 2
            k = 0
            while first + k * period <= t + 1e-9:
                k += 1
            return first + k * period

        rows = []
        for c in json.loads((out / "latch.json").read_text()).get("checks", []):
            if c.get("type") != "latch_check":
                continue
            launch = c["source_clock_path"][0]["arrival"] * 1e9 if c.get("source_clock_path") else 0.0
            opens = edge_after(c["target_clock_edge"], launch)
            arrival, margin = c["data_arrival_time"] * 1e9, c.get("margin", 0.0) * 1e9
            rows.append({"start": rtl_name(c["startpoint"], "start"), "end": rtl_name(c["endpoint"], "end"), "end_pin": c["endpoint"],
                         "arrival_ns": arrival,
                         "open_ns": opens, "close_ns": opens + period / 2, "setup_ns": margin, "borrow_ns": max(0.0, arrival - opens),
                         "left_ns": opens + period / 2 - margin - arrival, "slack_ns": c["slack"] * 1e9})
        rows.sort(key=lambda r: r["left_ns"])
        borrowers = [r for r in rows if r["borrow_ns"] > 1e-6]
        groups: dict[str, dict] = {}           # 每一排锁存器（同一个寄存器名）里，数据到得最晚的那一个
        for r in rows:
            base = re.sub(r"\[\d+\]$", "", r["end"])
            if base not in groups or r["arrival_ns"] > groups[base]["arrival_ns"]:
                groups[base] = {k: r[k] for k in ("arrival_ns", "open_ns", "close_ns", "borrow_ns", "setup_ns")}
        latch = {"count": len(rows), "borrowers": len(borrowers), "max_borrow_ns": max((r["borrow_ns"] for r in rows), default=0.0),
                 "limit_ns": period / 2 - max((r["setup_ns"] for r in rows), default=0.0), "worst": rows[:3], "groups": groups}
        res["latch"] = latch
        hard = json.loads((out / "maxff.json").read_text()).get("checks", []) if (out / "maxff.json").exists() else []
        late = [c for c in json.loads((out / "latch.json").read_text()).get("checks", []) if c["slack"] < -1e-12]
        checks = sorted(hard + late, key=lambda c: c["slack"])[:paths]

    for c in checks:
        st = stages(c, p)
        arrival = c["data_arrival_time"] * 1e9
        required = c["required_time"] * 1e9
        tcq = st[0]["delay"] if st and st[0]["inst"] in regs else 0.0
        res["paths"].append({"start": rtl_name(c["startpoint"], "start"), "end": rtl_name(c["endpoint"], "end"),
                             "start_pin": c["startpoint"], "end_pin": c["endpoint"],
                             "arrival_ns": arrival, "required_ns": required, "slack_ns": c["slack"] * 1e9,
                             "setup_ns": period - required, "tcq_ns": tcq, "logic_ns": arrival - tcq,
                             "levels": max(0, len(st) - 2), "stages": st})
    if "--hold" in argv and (out / "min.json").exists():
        res["hold"] = [{"start": rtl_name(c["startpoint"], "start"), "end": rtl_name(c["endpoint"], "end"), "slack_ns": c["slack"] * 1e9}
                       for c in json.loads((out / "min.json").read_text()).get("checks", [])]
    if "--json" in argv:
        print(json.dumps(res, ensure_ascii=False))
        return 0

    w = res["paths"][0] if res["paths"] else None
    print(f"OpenSTA：{p['library']}（{p['node']}），工艺角 {corner}（{p['cond'][corner]}），时钟周期 {period:g} ns（{1000 / period:.0f} MHz）")
    print(f"输入端口延迟 {in_delay:g} ns；时钟按理想时钟（没有时钟树），连线{'按库里的线负载模型估' if p['key'] == 'sky130' else '不计（库里没有线负载模型）'}")
    if not w:
        print("没有受约束的路径")
        return 0
    ok = "满足" if w["slack_ns"] >= 0 else "不满足"
    print(f"最差余量（WNS）{w['slack_ns']:+.3f} ns，{ok}；所有违例加起来（TNS）{tns:.3f} ns")
    print(f"最慢的路径：{w['start']} → {w['end']}")
    if latch:
        # 有锁存器的设计里，路径可以从半拍的地方出发、跨过时钟沿，“时钟到输出 + 逻辑 + 建立时间”那种拆法不适用，直接给到达和要求的时刻
        print(f"  {w['levels']} 级组合逻辑，余量 {w['slack_ns']:.3f} ns")
        print(f"锁存器 {latch['count']} 个，其中 {latch['borrowers']} 个的数据在开门之后才到（借了下一段的时间）")
        print(f"  借得最多的 {latch['max_borrow_ns']:.3f} ns；上限 = 半个周期 − 建立时间 = {latch['limit_ns']:.3f} ns")
        for r in latch["worst"]:
            print(f"    {r['end']:<10} 数据 {r['arrival_ns']:7.3f} ns 到；门 {r['open_ns']:.3f} ns 开、{r['close_ns']:.3f} ns 关："
                  f"借 {r['borrow_ns']:.3f} ns，还能再晚 {r['left_ns']:.3f} ns")
    else:
        print(f"  = 时钟到输出 {w['tcq_ns']:.3f} + {w['levels']} 级组合逻辑 {w['arrival_ns'] - w['tcq_ns']:.3f} + 建立时间 {w['setup_ns']:.3f} ns"
              f"，余量 {w['slack_ns']:.3f} ns")
    if "--detail" in argv:
        print("  逐级（单元，这一级的延迟 ns，累计到达时间 ns，输出端的负载电容 fF，驱动的线）：")
        for k, s in enumerate(w["stages"]):
            print(f"  {k:>3}  {s['cell']:<14} {s['delay']:6.3f}  {s['at']:7.3f}  {s['load_ff']:6.1f}  {s['net']}")
    print(f"余量最小的 {len(res['paths'])} 个终点（每个终点只算它最慢的一条路径）：")
    for q in res["paths"]:
        print(f"  {q['slack_ns']:7.3f} ns  {q['end']:<26} ← {q['start']}")
    if res.get("hold"):
        print("保持时间（最短的路径）：")
        for q in res["hold"]:
            print(f"  {q['slack_ns']:7.3f} ns  {q['end']:<26} ← {q['start']}")
    if "--raw" in argv:
        # OpenSTA 自己的报告原文：有锁存器时看借得最多的那个锁存器，否则看最慢的那条路径
        pin = latch["worst"][0]["end_pin"] if latch and latch["worst"] else w["end_pin"]
        head = []
        for line in (out / "run.tcl").read_text().splitlines():
            head.append(line)
            if line.startswith("source "):
                break
        (out / "raw.tcl").write_text("\n".join(head + [f"report_checks -path_delay max -to [get_pins {{{pin}}}] -format full -digits 3"]) + "\n")
        r = subprocess.run([str(STA), "-no_splash", "-no_init", "-exit", str(out / "raw.tcl")], capture_output=True, text=True, timeout=1800)
        print(f"OpenSTA 的报告原文（终点 {rtl_name(pin, 'end')}）：")
        print(r.stdout.rstrip())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

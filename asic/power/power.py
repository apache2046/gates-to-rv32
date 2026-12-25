#!/usr/bin/env python3
"""功耗实验。每个子命令对应 Makefile 里的一个目标，加 --json 输出给画图的脚本用。

    report     OpenSTA 自己的报告，原样
    programs   单周期处理器跑四个程序，功耗花在哪        default   不仿真、只用默认活动率，会差多少
    modules    按模块分                                  hand      4 位计数器，自己算一遍，和 OpenSTA 对账
    bank       8 个字的寄存器组：不门控、工具门控、手工门控          gating    整颗处理器加上时钟门控
    mul        操作数隔离                                code      二进制、格雷码、独热码
    glitch     给每个单元填上延迟，毛刺花了多少            corners   三个工艺角
    cores      四颗处理器，同样的程序，每条指令多少能量    race      门控单元自己的延迟，会不会出错

所有的数都是综合之后、布线之前的：没有连线，没有时钟树，存储器不算在内。时钟频率一律 50 MHz。
"""
from __future__ import annotations

import json
import re
import sys

import flow
from flow import B, HERE, ROOT

TABLE = HERE / "designs.txt"
PROGS = {"spin": "原地转圈", "copy": "搬数据", "sort": "排序", "crc": "算 CRC"}
MHZ, V = 50.0, 1.8


def clocknet(p: dict, vdd: float = V) -> float:
    """时钟线自己的翻转功耗（µW）。OpenSTA 把一根线的功耗记在驱动它的单元头上；clk 是从端口进来的，没有单元驱动，报告里漏掉了，这里补算：C·V²·f。"""
    return (p["clkcap"] or 0) * vdd * vdd * MHZ


def split(p: dict, vdd: float = V) -> dict:
    """把 OpenSTA 的报告整理成三份：时钟（时钟线 + 触发器和门控单元内部随时钟花掉的）、数据、漏电。"""
    g = p["groups"]
    clk = clocknet(p, vdd)
    seq, comb, cg = g["Sequential"], g["Combinational"], g["Clock"]
    out = {"clknet": clk, "flops": seq["internal"], "cg": cg["internal"] + cg["switching"], "comb": comb["internal"] + comb["switching"], "q": seq["switching"], "leak": g["Total"]["leakage"]}
    out["total"] = sum(out.values())
    return out


def core(design: str, prog: str, icg: bool = False, cycles: int = 2000, corner: str = "tt", **kw) -> dict:
    net = flow.netlist(design, icg=icg)
    sim = flow.simulate(design, prog, net, cycles=cycles)
    p = split(flow.power(net, sim["vcd"], corner=corner, **kw), flow.VDD[corner])
    return {**p, "cycles": sim["cycles"], "area": flow.summary[net]["area"], "flopcount": flow.summary[net]["n_ff"]}


def small(design: str, tb: str, icg: bool = False, defs: tuple[str, ...] = (), sdf: bool = False, load: float = 0.0335) -> dict:
    net = flow.netlist(design, icg=icg, table=TABLE)
    f = None
    if sdf:
        f = flow.delays(net, top=tb)
    sim = flow.bench(tb, net, defs=defs, sdf=f)
    raw = flow.power(net, sim["vcd"], scope=f"tb_{tb}/dut", top=tb, load=load, name=f"power_{net.stem}{'_sdf' if sdf else ''}")
    return {**split(raw), "area": flow.summary[net]["area"], "raw": raw["groups"], "vcd": str(sim["vcd"])}


# ───────────────────────── 整颗处理器 ─────────────────────────
def report(js: bool) -> object:
    """交给 OpenSTA 的脚本，和它原样的回答。"""
    net = flow.netlist("core_single")
    sim = flow.simulate("core_single", "crc", net)
    text = flow.sta(net, [f"read_vcd -scope tb_gl/dut build/{sim['vcd'].name}", "report_power"], name="report_crc")
    script = (B / "report_crc.tcl").read_text(encoding="utf-8")
    if js:
        return {"script": script, "report": text}
    print("交给 OpenSTA 的脚本，build/report_crc.tcl：\n")
    print("  " + script.strip().replace("\n", "\n  "))
    print("\n它的回答，单位是瓦：\n")
    print("  " + text[text.index("Group"):].strip().replace("\n", "\n  "))
    return None


def programs(js: bool) -> object:
    rows = {p: core("core_single", p) for p in PROGS}
    if js:
        return rows
    print(f"core_single，{MHZ:.0f} MHz，1.8 V，25 °C，综合后的网表（{rows['crc']['flopcount']} 个触发器）。单位 µW")
    print("程序           时钟线   触发器内部   组合逻辑   触发器输出    漏电     合计    其中时钟")
    for p, r in rows.items():
        clk = r["clknet"] + r["flops"]
        print(f"{p:<5}{PROGS[p]}{'　' * (4 - len(PROGS[p]))} {r['clknet']:7.0f}   {r['flops']:8.0f}   {r['comb']:8.0f}   {r['q']:9.1f}   {r['leak']:6.3f}   {r['total']:6.0f}    {100 * clk / r['total']:4.0f}%")
    return None


def default(js: bool) -> object:
    net = flow.netlist("core_single")
    guess = split(flow.power(net, None))
    real = {p: core("core_single", p) for p in ("spin", "crc")}
    if js:
        return {"guess": guess, **real}
    print("core_single 的组合逻辑功耗（µW）")
    print(f"  不仿真，每根输入线假设每个周期翻 0.1 次：{guess['comb']:7.0f}")
    print(f"  仿真 spin（原地转圈）：　　　　　　　　　{real['spin']['comb']:7.1f}")
    print(f"  仿真 crc（一直在算）：　　　　　　　　　 {real['crc']['comb']:7.0f}")
    return None


def modules(js: bool) -> object:
    flow.sh([sys.executable, "-B", ROOT / "tools/asic.py", "tree", "core_single", "--netlist"])
    net = ROOT / "asic/build/core_single__sky130_tt_hier.v"
    names = {"u_regs": "寄存器堆", "u_alu": "ALU", "u_dec": "译码器", "u_lsu": "访存对齐"}
    out = {}
    for prog in ("crc", "copy"):
        sim = flow.simulate("core_single", prog, net, depth=3)
        lines = [f"read_vcd -scope tb_gl/dut build/{sim['vcd'].name}", 'puts "A"', "report_power -format json -digits 6"]
        for i in ["dut", *(f"dut/{n}" for n in names)]:
            lines += [f'puts "I {i}"', f"report_power -format json -digits 6 -instances [get_cells {i}]"]
        text = flow.sta(net, [*lines, 'puts "I end"'], name=f"modules_{prog}")
        total = flow.first_json(text[text.index("A\n"):])["Total"]["total"]
        part = {}
        for name, block in re.findall(r"^I (\S+)\n(.*?)(?=^I )", text, re.M | re.S):
            vals = re.findall(r'"total":\s*"?([-+\d.eE]+)', block)
            part[name] = 1e6 * float(vals[-1])
        row = {zh: part[f"dut/{n}"] for n, zh in names.items()}
        row["其余（PC、比较器、选择器）"] = 1e6 * float(total) - sum(row.values())
        out[prog] = row
    if js:
        return out
    print("core_single 保留模块层次再综合一遍，按模块分（µW，不含时钟线）")
    print("  " + "模块" + " " * 26 + "".join(f"{p:>8}" for p in out))
    for zh in out["crc"]:
        print(f"  {zh}{' ' * (30 - sum(2 if ord(c) > 255 else 1 for c in zh))}" + "".join(f"{out[p][zh]:8.0f}" for p in out))
    return None


def gating(js: bool) -> object:
    rows = {p: (core("core_single", p), core("core_single", p, icg=True)) for p in PROGS}
    if js:
        return rows
    a, b = rows["crc"]
    print("core_single 加上时钟门控（综合时 --icg，RTL 一个字没改）。单位 µW，时钟 = 时钟线 + 触发器内部 + 门控单元")
    print("程序      时钟：之前 → 之后     组合逻辑：之前 → 之后     合计：之前 → 之后")
    for p, (x, y) in rows.items():
        c = [r["clknet"] + r["flops"] + r["cg"] for r in (x, y)]
        print(f"{p:<8}  {c[0]:6.0f} → {c[1]:5.0f}           {x['comb']:6.0f} → {y['comb']:5.0f}            {x['total']:6.0f} → {y['total']:5.0f}   省 {100 * (1 - y['total'] / x['total']):.0f}%")
    print(f"面积 {a['area']:.0f} → {b['area']:.0f} µm²：每一位前面那个“写还是不写”的选择器不要了")
    return None


def corners(js: bool) -> object:
    net = flow.netlist("core_single", icg=True)
    out = {}
    for c in ("tt", "ss", "ff"):
        r = core("core_single", "crc", icg=True, corner=c, name=f"corner_{c}")
        text = flow.sta(net, ["report_clock_min_period -include_port_paths"], corner=c, name=f"fmax_{c}")
        r["fmax"] = float(re.search(r"fmax = ([\d.]+)", text)[1])
        out[c] = r
    if js:
        return out
    base = out["tt"]
    print("同一份网表、同一份翻转记录（crc），换三个工艺角的库")
    print("工艺角             翻转和内部 µW   是 tt 的   V² 的比值      漏电 µW     最高频率 MHz")
    for c, r in out.items():
        v = flow.VDD[c]
        dyn, d0 = r["total"] - r["leak"], base["total"] - base["leak"]
        print(f"{flow.cellsim.CORNER[c]:<14}   {dyn:10.0f}       {dyn / d0:5.2f}      {(v / 1.8) ** 2:5.2f}       {r['leak']:8.3f}       {r['fmax']:6.0f}")
    return None


CORES = {"core_multi": "多周期", "core_single": "单周期", "core_pipe": "五级流水", "core_trap": "流水 + 中断"}


def cores(js: bool) -> object:
    count = flow.simulate("core_single", "crc", flow.netlist("core_single", icg=True))["cycles"]          # 单周期处理器：周期数就是指令数
    out = {}
    for d in CORES:
        net = flow.netlist(d, icg=True)
        text = flow.sta(net, ["report_clock_min_period -include_port_paths"], name=f"fmax_{d}")
        r = {"fmax": float(re.search(r"fmax = ([\d.]+)", text)[1]), "area": flow.summary[net]["area"]}
        ideal, real = (flow.simulate(d, "crc", net, sdf=s, cycles=20000) for s in (None, flow.delays(net)))
        if ideal["mem"].read_text() != real["mem"].read_text():
            sys.exit(f"{d}：加上延迟之后，程序的结果变了")
        r["cpi"] = ideal["cycles"] / count
        for k, s in (("ideal", ideal), ("real", real)):
            r[k] = split(flow.power(net, s["vcd"], name=f"cores_{d}_{k}"))
            r[k]["epi"] = r[k]["total"] / MHZ * r["cpi"]
        r["mips"] = r["fmax"] / r["cpi"]
        out[d] = r
    if js:
        return out
    print(f"四颗处理器跑 crc（{count} 条指令），都加了时钟门控，50 MHz，1.8 V，毛刺也算在内。能量 = 功率 ÷ 频率 × CPI")
    print("处理器          面积 µm²   最高频率    CPI   百万条/秒   功率 µW   时钟和触发器   每条指令 pJ")
    for d, r in out.items():
        p = r["real"]
        zh = CORES[d] + " " * (14 - sum(2 if ord(c) > 255 else 1 for c in CORES[d]))
        print(f"{zh}  {r['area']:7.0f}   {r['fmax']:5.0f} MHz    {r['cpi']:4.2f}     {r['mips']:5.0f}      {p['total']:6.0f}        {p['clknet'] + p['flops'] + p['cg']:6.0f}        {p['epi']:6.1f}")
    return None


def race(js: bool) -> object:
    """门控单元自己有延迟：后面的触发器晚收到时钟，新数据可能抢先到了。"""
    out = {}
    for d in ("core_single", "core_multi"):
        net = flow.netlist(d, icg=True)
        text = flow.sta(net, ["set_propagated_clock [all_clocks]", "report_checks -path_delay min -format full_clock_expanded -digits 3"], name=f"race_{d}")
        late = max(float(x) for x in re.findall(r"^\s*([\d.]+)\s+[\d.]+ \^ \S+/GCLK", text, re.M))
        got = [flow.simulate(d, "crc", net, sdf=s, cycles=20000)["mem"].read_text().split()[0] for s in (None, flow.delays(net), flow.delays(net, icg=True))]
        num = lambda what: float(re.search(rf"^ *(-?\d+\.\d+) +(?:-?\d+\.\d+ +)?{what}", text, re.M)[1])           # noqa: E731
        out[d] = {"slack": num("slack"), "late": late, "answers": got, "data": num("data arrival time"), "hold": num("library hold time"), "path": re.findall(r"(?:Startpoint|Endpoint): (?:dut\.)?(\S+)_reg\s", text)}
    if js:
        return out
    print("程序 crc 的答案，三种仿真；和 OpenSTA 让时钟真的穿过门控单元之后，最紧的保持时间余量")
    print("处理器    单元没有延迟   有延迟，时钟同时到   有延迟，门控单元也有      门控时钟晚到    保持时间余量")
    for d, r in out.items():
        a = r["answers"]
        print(f"{CORES[d]}      {a[0]}         {a[1]}             {a[2]}            {r['late']:.3f} ns      {r['slack']:+.3f} ns" + ("  ← 不够" if r["slack"] < 0 else ""))
    r = out["core_multi"]
    print(f"多周期最紧的路 {r['path'][0]} → {r['path'][1]}：新数据 {r['data']:.3f} ns 就到，时钟 {r['late']:.3f} ns 才到，还要保持 {r['hold']:.3f} ns")
    return None


# ───────────────────────── 小电路 ─────────────────────────
def pins_of(net) -> tuple[list[tuple[str, str, dict[str, str]]], dict]:
    text = net.read_text(encoding="utf-8")
    cells = [(t, n.strip().lstrip("\\"), dict(re.findall(r"\.(\w+)\(\s*([^()]*?)\s*\)", body))) for t, n, body in re.findall(r"^\s*(sky130_fd_sc_hd__\w+)\s+(\\\S+\s|\w+)\s*\((.*?)\);", text, re.M | re.S)]
    return cells, {c["name"]: c for c in flow.cellsim.libview.load(flow.cellsim.lib_path())["cells"]}


def toggles(vcd: str) -> tuple[dict[str, int], float]:
    """VCD 里每一位翻了多少次，和记录的长度（ns）。"""
    width, names, last, count, t0, t, head = {}, {}, {}, {}, None, 0, True
    for line in open(vcd, encoding="utf-8"):
        s = line.split()
        if not s:
            continue
        if s[0] == "$var":
            width[s[3]] = int(s[2])
            names.setdefault(s[3], []).append(s[4] + (s[5] if len(s) > 6 and int(s[2]) == 1 else ""))
        elif head:
            head = s[0] != "$enddefinitions"
        elif s[0][0] == "#":
            t = int(s[0][1:])
            t0 = t if t0 is None else t0
        elif s[0][0] in "01xzbB" and s[0][0] != "$":
            val, ident = (s[0][0], s[0][1:]) if s[0][0] in "01xz" else (s[0][1:], s[1])
            val = val.rjust(width[ident], "0")
            old = last.get(ident)
            if old:
                for k, (a, b) in enumerate(zip(old[::-1], val[::-1])):
                    if a != b:
                        for n in names[ident]:
                            key = n if width[ident] == 1 else f"{n}[{k}]"
                            count[key] = count.get(key, 0) + 1
            last[ident] = val
    return count, (t - t0) / 1000


def hand(js: bool) -> object:
    r = small("pw_code0", "count_code", defs=("CODE=0",), load=0.05)
    cells, lib = pins_of(flow.netlist("pw_code0", table=TABLE))
    n, ns = toggles(r["vcd"])
    cap, drv = {}, {}
    for t, _, p in cells:
        for q in lib[t]["pins"]:
            w = p.get(q["name"], "").replace(" ", "").lstrip("\\")
            if q["direction"] == "input":
                cap[w] = cap.get(w, 0) + (q.get("cap") or q.get("capacitance") or 0)
            elif q["direction"] == "output" and w:
                drv[w] = t.split("__")[1]
    rows = []
    for w in drv:
        c = cap.get(w, 0) + (0.05 if re.match(r"q\[\d\]$", w) else 0)
        per = n.get(w, 0) / (ns / 20)
        rows.append((w, drv[w], 1000 * c, per, 0.5 * c * V * V * n.get(w, 0) / ns * 1000))
    rows.sort(key=lambda x: -x[4])
    mine, tool = sum(x[4] for x in rows), r["raw"]["Total"]["switching"]
    if js:
        return {"rows": rows, "mine": mine, "tool": tool}
    print("4 位二进制计数器，50 MHz，每个输出接 50 fF。每根线：½ × C × V² × 每秒翻的次数")
    print("  线          由谁驱动        电容 fF    每周期翻几次     µW")
    for w, d, c, per, p in rows:
        print(f"  {w:<10}  {d:<12}  {c:8.2f}      {per:6.3f}     {p:7.3f}")
    print(f"  自己算的合计 {mine:.3f} µW，OpenSTA 报的翻转功耗 {tool:.3f} µW，相差 {100 * (mine / tool - 1):+.1f}%")
    return None


def bank(js: bool) -> object:
    kinds = (("不门控", "pw_bank0", False), ("工具门控", "pw_bank0", True), ("手工门控", "pw_bank1", False))
    out = {zh: {pct: small(d, "bank", icg, (f"GATE={d[-1]}", f"PCT={pct}")) for pct in (100, 50, 10)} for zh, d, icg in kinds}
    if js:
        return out
    print("8 个 32 位的字，50 MHz。每个周期有这么大的机会写一个字：合计功耗 µW（含时钟线）")
    print("              100%      50%      10%      面积 µm²")
    for zh, r in out.items():
        print(f"  {zh}{'　' * (4 - len(zh))}  {r[100]['total']:6.0f}   {r[50]['total']:6.0f}   {r[10]['total']:6.0f}      {r[10]['area']:6.0f}")
    return None


def mul(js: bool) -> object:
    names = {0: "操作数直接进", 1: "不用时压成 0", 2: "不用时保持不动"}
    out = {zh: {n: small(f"pw_mul{m}", "mul_iso", defs=(f"MODE={m}", f"EVERY={n}")) for n in (1, 8)} for m, zh in names.items()}
    if js:
        return out
    print("16 × 16 乘法器，50 MHz，输入每个周期都换。合计功耗 µW（含时钟线）")
    print("                    每个周期都用    八个周期用一次     面积 µm²")
    for zh, r in out.items():
        print(f"  {zh}{'　' * (7 - len(zh.replace(' 0', '零')))}  {r[1]['total']:8.0f}         {r[8]['total']:8.0f}          {r[8]['area']:6.0f}")
    return None


def code(js: bool) -> object:
    names = {0: "二进制", 1: "格雷码", 2: "独热码"}
    flips = {c: int(re.search(r"翻了 (\d+) 位", flow.bench("count_code", None, ["rtl/count_code.sv"], (f"CODE={c}",))["out"])[1]) for c in names}
    out = {zh: {"flips": flips[c] / 160, **{str(f): small(f"pw_code{c}", "count_code", defs=(f"CODE={c}",), load=f / 1000) for f in (33, 1000)}} for c, zh in names.items()}
    if js:
        return out
    print("0 – 15 循环计数，50 MHz。合计功耗 µW（含时钟线）")
    print("          每周期翻几根线    每根线 33 fF（附近的门）    每根线 1000 fF（很长的线）")
    for zh, r in out.items():
        print(f"  {zh}       {r['flips']:5.2f}               {r['33']['total']:6.1f}                      {r['1000']['total']:6.1f}")
    return None


def glitch(js: bool) -> object:
    out = {}
    for m, zh in ((0, "乘法器"),):
        out[zh] = [small(f"pw_mul{m}", "mul_iso", defs=(f"MODE={m}", "EVERY=1"), sdf=s) for s in (False, True)]
    net = flow.netlist("core_single", icg=True)
    sims = [flow.simulate("core_single", "crc", net, sdf=s) for s in (None, flow.delays(net))]
    if sims[0]["mem"].read_text() != sims[1]["mem"].read_text():
        sys.exit("加上延迟之后，程序的结果变了")
    out["处理器"] = [{**split(flow.power(net, s["vcd"], name=f"glitch_{k}")), "vcd": str(s["vcd"])} for k, s in enumerate(sims)]
    flips = {k: [sum(toggles(x["vcd"])[0].values()) for x in v] for k, v in out.items()}
    if js:
        return {"power": out, "flips": flips}
    print("同样的网表、同样的输入，仿真两遍：先让单元没有延迟，再给每个单元填上它自己的延迟")
    print("                          一共翻了多少次            组合逻辑 µW       毛刺占")
    for k, note in (("乘法器", "16 × 16，每个周期换操作数"), ("处理器", "core_single，门控，crc")):
        (p, r), (n, m) = out[k], flips[k]
        print(f"  {k}（{note}）\n                       {n:8d} → {m:8d}        {p['comb']:6.0f} → {r['comb']:6.0f}       {100 * (1 - p['comb'] / r['comb']):.0f}%")
    return None


def main(argv: list[str]) -> int:
    cmds = {f.__name__: f for f in (report, programs, default, modules, hand, bank, gating, mul, code, glitch, corners, cores, race)}
    if not argv or argv[0] not in cmds:
        print(__doc__)
        return 2
    r = cmds[argv[0]]("--json" in argv)
    if r is not None:
        print(json.dumps(r, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

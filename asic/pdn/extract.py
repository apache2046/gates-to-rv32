#!/usr/bin/env python3
"""从做完的处理器版图里取出这一章要用的数据，写进 data/。读这一章不需要运行它：结果已经在 data/ 里。

    python3 extract.py all          全部（make data，约 4 分钟）。也可以只写下面的几个名字，用空格隔开：
      grid       单元从电源取多少电流、每根电源条在哪里，以及 PDNSim 算的压降和最大电流 → rv32_cells.csv rv32_grid.csv rv32_em.csv
      current    带着版图延迟跑一遍程序，数每一次翻转搬了多少电荷 → rv32_current.csv
      cellcap    静止的单元，电源和地之间有多大电容；各类单元有多少、占多大面积 → cellcap.csv rv32_area.csv
      volts      换工艺库的电压，最慢的路变成多少 → rv32_volts.csv
      miller     耦合电容乘几倍，再加时间窗口，最慢的路变成多少 → rv32_miller.csv
      wirecap    PDK 里现成的两份线电容 → wirecap.csv
      report     后端报告里和线有关的数 → rv32_report.csv soc_report.csv
      pairs      挨着走的线：耦合、时间窗口、余量 → rv32_pairs.csv
      coupling   每根线的电容有多少是和邻居之间的 → rv32_wire.csv rv32_share.csv rv32_top.csv

要先有处理器的版图：在 asic/gds 里 make gds D=rv32。没有就说一句，不算出错。中间文件在 build/ 里。
"""
from __future__ import annotations

import csv
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "tools")]
from env import LOCAL  # noqa: E402
from gds import BUILD, GDS, finished, native_env  # noqa: E402
from gds_read import read_def, read_lef  # noqa: E402
from gds_report import find  # noqa: E402
from gds_supply import SC  # noqa: E402
from setup_gds import PDK, PDK_ROOT, VENV  # noqa: E402

DATA, B = HERE / "data", HERE / "build"
RUN = BUILD / "rv32" / "run"
VDD = 1.8
LIB = SC / "lib" / "sky130_fd_sc_hd__tt_025C_1v80.lib"
CORNER = "nom_tt_025C_1v80"


def final(kind: str, pat: str, *sub: str) -> Path:
    return next((RUN / "final" / Path(kind, *sub)).glob(pat))


def openroad(name: str, body: str) -> str:
    """读进版图、约束、线的电阻电容，再执行 body；返回打印的全部文字。"""
    odb = next(find(RUN, "Odb.CellFrequencyTables").glob("*.odb"))
    tcl = B / f"{name}.tcl"
    tcl.write_text(f"""read_liberty {{{LIB}}}
read_db {{{odb}}}
read_sdc {{{final('sdc', '*.sdc')}}}
set_propagated_clock [all_clocks]
read_spef {{{final('spef', '*.spef', 'nom')}}}
{body}
exit
""")
    r = subprocess.run([str(VENV / "bin" / "openroad"), "-exit", "-threads", "2", "-no_splash", str(tcl)], env=native_env(2), cwd=B, capture_output=True, text=True)
    if r.returncode:
        sys.exit("OpenROAD 出错：\n" + (r.stdout + r.stderr)[-1800:])
    return r.stdout + r.stderr


def inst_power(text: str) -> dict[str, tuple[float, float, float]]:
    """report_power -instances 的表 → {单元: (内部, 翻转, 漏电)}，瓦。"""
    out = {}
    for t in text.splitlines():
        w = t.split()
        if len(w) == 5 and re.fullmatch(r"[\d.e+-]+", w[0]) and not w[4].startswith("("):
            out[w[4].replace("\\", "")] = tuple(map(float, w[:3]))
    return out


# ───────────────────────────────── 供电网格 ─────────────────────────────────
def corner_of(d, net: str) -> tuple[float, float]:
    """电源从左下角的一个点进来时，那个点在哪里（和 tools/gds_supply.py 的 --weak 相同）。"""
    segs = [s for s in d.snets[net].segs if s.layer == "met5" and not s.via]
    s = min(segs, key=lambda s: (s.y0, min(s.x0, s.x1)))
    return d.um(min(s.x0, s.x1)), d.um(s.y0)


def grid() -> None:
    d = read_def(final("def", "*.def"))
    lef = read_lef(SC / "lef" / "sky130_fd_sc_hd.lef")
    read_lef(SC / "lef" / "sky130_ef_sc_hd.lef", lef)
    (B / "p_inst.txt").unlink(missing_ok=True)
    cmd = f"report_power -instances [get_cells *] -digits 9 > {{{B / 'p_inst.txt'}}}\n"
    for net, v in (("VPWR", VDD), ("VGND", 0.0)):
        x, y = corner_of(d, net)
        (B / f"{net}.src").write_text(f"{x + 1.0},{y},1.6,{v}\n")
        cmd += f"set_pdnsim_net_voltage -net {net} -voltage {v}\n"
        for tag, src in (("full", ""), ("corner", f"-vsrc {{{B / f'{net}.src'}}}")):
            cmd += f"analyze_power_grid -net {net} -voltage_file {{{B / f'{net}_{tag}.csv'}}} -enable_em -em_outfile {{{B / f'{net}_{tag}_em.csv'}}} {src}\n"
    openroad("grid", cmd)
    p = inst_power((B / "p_inst.txt").read_text())
    drop: dict[str, dict[str, int]] = {}
    for net, v in (("VPWR", VDD), ("VGND", 0.0)):
        for tag in ("full", "corner"):
            for r in csv.DictReader(open(B / f"{net}_{tag}.csv")):
                drop.setdefault(r["Instance"].replace("\\", ""), {})[f"{net}_{tag}"] = round(abs(float(r["Voltage"]) - v) * 1e6)
    rails = {net: sorted(d.um(s.y0) for s in d.snets[net].segs if s.shape == "FOLLOWPIN") for net in ("VPWR", "VGND")}
    rows, total = [], 0.0
    for i in d.insts.values():
        amps = sum(p.get(i.name, (0, 0, 0))) / VDD * 1e6
        if amps < 1e-4:                                   # 填充、去耦电容、阱接触：不取电流
            continue
        total += amps
        x = d.um(i.x) + lef.macros[i.cell].w / 2
        y0 = d.um(i.y)
        up = i.orient in ("N", "FN")                       # 正放：地在下面、电源在上面；翻过来就反了
        ys = {"VPWR": y0 + 2.72 if up else y0, "VGND": y0 if up else y0 + 2.72}
        near = {n: min(rails[n], key=lambda q, n=n: abs(q - ys[n])) for n in ys}
        dr = drop[i.name]
        rows.append([f"{x:.2f}", f"{near['VPWR']:g}", f"{near['VGND']:g}", f"{amps:.4g}", dr["VPWR_full"], dr["VGND_full"], dr["VPWR_corner"], dr["VGND_corner"]])
    with open(DATA / "rv32_cells.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["x_um", "vpwr_y", "vgnd_y", "uA", "pdnsim_vpwr_full_uV", "pdnsim_vgnd_full_uV", "pdnsim_vpwr_corner_uV", "pdnsim_vgnd_corner_uV"])
        w.writerows(sorted(rows, key=lambda r: (float(r[1]), float(r[0]))))
    straps = []
    for net in ("VPWR", "VGND"):
        for s in d.snets[net].segs:
            if s.via or s.layer not in ("met1", "met4", "met5") or (s.layer == "met1" and s.shape != "FOLLOWPIN"):
                continue
            straps.append([net, s.layer, f"{d.um(s.x0):g}", f"{d.um(s.y0):g}", f"{d.um(s.x1):g}", f"{d.um(s.y1):g}", f"{d.um(s.w):g}"])
    with open(DATA / "rv32_grid.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["net", "layer", "x0_um", "y0_um", "x1_um", "y1_um", "width_um"])
        w.writerows(straps)
    via = {"met1-met2": "via", "met2-met3": "via2", "met3-met4": "via3", "met4-met5": "via4"}
    most = {(net, tag, k): 0.0 for net in ("VPWR", "VGND") for tag in ("full", "corner") for k in ("met1", "met4", "met5", *via.values())}
    for net, tag in {k[:2] for k in most}:                 # 一行一段：两头在同一层的是金属，不在同一层的是通孔
        for r in csv.DictReader(open(B / f"{net}_{tag}_em.csv")):
            a, b = sorted((r["Node0 Layer"], r["Node1 Layer"]))
            k = (net, tag, a if a == b else via[f"{a}-{b}"])
            most[k] = max(most.get(k, 0.0), abs(float(r["Current"])) * 1e3)
    with open(DATA / "rv32_em.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["net", "feed", "part", "mA"])
        w.writerows([*k, f"{ma:.4f}"] for k, ma in most.items())
    print(f"rv32_cells.csv：{len(rows):,} 个取电流的单元，合计 {total / 1000:.4f} mA；rv32_grid.csv：{len(straps)} 段")


# ───────────────────────────────── 电流随时间怎样变 ─────────────────────────────────
def simulate(vcd: Path) -> None:
    """最后的网表加上典型 corner 的版图延迟，跑设计目录里的 prog.hex，每一条线的每一次变化都写进 vcd。"""
    cells, tb = PDK_ROOT / PDK / "libs.ref" / "sky130_fd_sc_hd" / "verilog", GDS / "designs" / "rv32"
    exe, bin_ = B / "rv32_sdf.vvp", LOCAL / "oss-cad-suite" / "bin"
    sdf = final("sdf", "*.sdf", CORNER)
    cmd = [str(bin_ / "iverilog"), "-g2012", "-o", str(exe), "-s", "tb", "-DGATE", "-DUNIT_DELAY=", "-gspecify", "-ginterconnect", "-Ttyp", f'-DSDF_FILE="{sdf}"', "-DHALF=10",
           str(cells / "primitives.v"), str(cells / "sky130_fd_sc_hd.v"), str(final("nl", "*.nl.v")), str(tb / "tb.sv")]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit("iverilog 出错：\n" + (r.stdout + r.stderr)[-1500:])
    r = subprocess.run([str(bin_ / "vvp"), "-n", str(exe), f"+prog={tb / 'prog.hex'}", f"+vcd={vcd}", "+all"], capture_output=True, text=True)
    if "PASS" not in r.stdout:
        sys.exit("带延迟的仿真没有通过：\n" + (r.stdout + r.stderr)[-1500:])


def pin_caps() -> dict[tuple[str, str], float]:
    """工艺库里每个输入脚的电容，飞法：{(单元, 引脚): fF}。"""
    out, cell, pin = {}, "", ""
    for t in LIB.read_text().splitlines():
        if m := re.match(r'\s*cell \("(\w+)"\)', t):
            cell = m[1]
        elif m := re.match(r'\s*pin \("(\w+)"\)', t):
            pin = m[1]
        elif cell and pin and (m := re.match(r"\s*capacitance : ([\d.e+-]+)", t)) and (cell, pin) not in out:
            out[(cell, pin)] = float(m[1]) * 1000
    return out


def read_spef(path: Path) -> dict[str, dict]:
    """{线: {"c": 线的电容 fF（对地 + 对邻居），"cc": 和邻居之间的，"near": {邻居: fF}, "drv": (单元, 类型, 脚), "loads": [(单元, 类型, 脚)]}}。"""
    names: dict[str, str] = {}
    nets: dict[str, dict] = {}
    cur, mode, me = None, "", ""

    def full(tok: str) -> tuple[str, str]:                 # "*34944:A" → (实例名, 脚)；"*174:8" 是线中间的一个节点
        a, _, b = tok.partition(":")
        return names.get(a, a), b
    for line in open(path, encoding="utf-8"):
        if line[0] == "*" and line[1:2].isdigit() and mode == "map":
            a, b = line.split()
            names[a] = b.replace("\\", "")
        elif line.startswith("*NAME_MAP"):
            mode = "map"
        elif line.startswith("*D_NET"):
            me = names.get(line.split()[1], line.split()[1])
            cur = nets[me] = {"c": 0.0, "cc": 0.0, "near": defaultdict(float), "drv": None, "loads": [], "r": 0.0}
            mode = "net"
        elif line.startswith("*CONN"):
            mode = "conn"
        elif line.startswith("*CAP"):
            mode = "cap"
        elif line.startswith("*RES"):
            mode = "res"
        elif line.startswith("*END"):
            mode, cur = "", None
        elif cur is not None and mode == "conn" and line.startswith("*I"):
            w = line.split()
            inst, pin = full(w[1])
            (cur["loads"].append((inst, w[4], pin)) if w[2] == "I" else cur.__setitem__("drv", (inst, w[4], pin)))
        elif cur is not None and mode == "cap":
            w = line.split()
            if len(w) == 3:
                cur["c"] += float(w[2]) * 1000
            elif len(w) == 4:
                a, b = full(w[1])[0], full(w[2])[0]
                v = float(w[3]) * 1000
                cur["c"] += v
                cur["cc"] += v
                cur["near"][b if a == me else a] += v
        elif cur is not None and mode == "res":
            w = line.split()
            if len(w) == 4:
                cur["r"] += float(w[3])
    return nets


def toggles(vcd: Path) -> tuple[dict[str, list[tuple[float, int]]], float]:
    """{线: [(时刻 ns, 变成的值)…]} 和仿真总时间。只留 0 和 1 之间的变化。"""
    ids: dict[str, list[tuple[str, int]]] = {}
    scope: list[str] = []
    out: dict[str, list[tuple[float, int]]] = defaultdict(list)
    last: dict[str, str] = {}
    unit, now, started = 1e-3, 0.0, False
    with open(vcd, encoding="utf-8") as f:
        for t in f:
            if t.startswith("$timescale"):
                n = re.search(r"(\d+)\s*([munpf]?s)", t if "$end" in t else t + next(f))
                unit = int(n[1]) * {"ns": 1.0, "ps": 1e-3, "fs": 1e-6}[n[2]]
            elif t.startswith("$scope"):
                scope.append(t.split()[2])
            elif t.startswith("$upscope"):
                scope.pop()
            elif t.startswith("$var") and scope == ["tb", "dut"]:
                w = t.split()
                name, wide = w[4].lstrip("\\"), int(w[2])
                rng = re.match(r"\[(\d+):(\d+)\]", w[5]) if len(w) > 6 and wide > 1 else None
                bits = [f"{name}[{int(rng[1]) - k}]" for k in range(wide)] if rng else [name + (w[5] if len(w) > 6 and w[5].startswith("[") else "")]
                ids.setdefault(w[3], []).append((bits, wide))
            elif t.startswith("$enddefinitions"):
                started = True
            elif started and t[0] == "#":
                now = int(t[1:]) * unit
            elif started and t[0] in "01xz":
                key, v = t[1:].strip(), t[0]
                for bits, wide in ids.get(key, ()):
                    old = last.get(bits[0])
                    if v in "01" and old in ("0", "1") and v != old:
                        out[bits[0]].append((now, int(v)))
                    last[bits[0]] = v
            elif started and t[0] == "b":
                val, key = t[1:].split()
                for bits, wide in ids.get(key, ()):
                    val2 = val.rjust(wide, val[0] if val[0] in "xz" else "0")
                    for name, v in zip(bits, val2):
                        old = last.get(name)
                        if v in "01" and old in ("0", "1") and v != old:
                            out[name].append((now, int(v)))
                        last[name] = v
    return out, now


STEP = 0.02                                                # 波形每一格 20 ps
FIRST, PERIOD, SKIP = 10.0, 20.0, 5                        # tb.sv：第一个上升沿在 10 ns，周期 20 ns；头几个周期在复位


def slews() -> dict[str, tuple[float, float]]:
    """每个单元输出脚的转换时间（20% 到 80%，纳秒）：{单元: (上升, 下降)}。"""
    out = openroad("slew", """foreach p [get_pins -of_objects [get_cells *] -filter direction==output] {
    puts "SLEW [get_full_name $p] [get_property $p slew_max_rise] [get_property $p slew_max_fall]"
}""")
    return {m[0].replace("\\", "").rsplit("/", 1)[0]: (float(m[1]), float(m[2])) for m in re.findall(r"^SLEW (\S+) ([\d.]+) ([\d.]+)", out, re.M)}


class Wave:
    """一条按相位叠起来的电流波形。电荷在 [a, b] 里匀速流过：只记起点和终点处斜率怎样变，最后累加两次。"""

    def __init__(self) -> None:
        self.n = round(PERIOD / STEP)
        self.edge = [0.0] * self.n                        # 电流在格子边上跳多少
        self.lean = [0.0] * self.n                        # 起点、终点不在格子边上时的修正
        self.q = 0.0

    def add(self, a: float, b: float, q: float) -> None:
        self.q += q
        rate = q / (b - a)
        for t, s in ((a, rate), (b, -rate)):
            x = (t % PERIOD) / STEP
            k = int(x)
            self.edge[(k + 1) % self.n] += s
            self.lean[k % self.n] += s * (k + 1 - x)

    def amps(self) -> list[float]:
        """每一格里的平均电流（电荷用 fC、时间用 ns，得到的就是微安）。"""
        out, level = [], 0.0
        for k in range(self.n):
            level += self.edge[k]
            out.append(level + self.lean[k])
        shift = self.q / PERIOD - sum(out) / self.n       # 跨过周期边界的那几次，起点在上一圈：补上常数
        return [x + shift for x in out]


def current() -> None:
    vcd = B / "rv32_sdf.vcd"
    simulate(vcd)
    nets, caps, slew = read_spef(final("spef", "*.spef", "nom")), pin_caps(), slews()
    ev, end = toggles(vcd)
    # 每个单元内部花掉的那一份，让 OpenSTA 按同一份波形算；再平分到它每一只脚的每一次翻转上（选择器的输出不动，选择端在翻，也要花）
    openroad("vcdpower", f"read_vcd -scope tb/dut {{{vcd}}}\nreport_power -instances [get_cells *] -digits 9 > {{{B / 'p_vcd.txt'}}}\nreport_power -digits 6 > {{{B / 'p_vcd_total.txt'}}}")
    p = inst_power((B / "p_vcd.txt").read_text())
    clocked, moved = {}, defaultdict(int)                  # 触发器 → 它的时钟线；别的单元 → 它所有的脚一共翻了几次
    for name, n in nets.items():
        for inst, cell, pin in [*n["loads"], *([n["drv"]] if n["drv"] else [])]:
            if "df" in cell and pin in ("CLK", "CLK_N", "GATE", "GCLK"):
                clocked[inst] = name
            moved[inst] += len(ev.get(name, ()))
    each = {i: p[i][0] * end * 1e6 / k / VDD for i, k in moved.items() if k and i in p and i not in clocked}      # 每次翻转内部流过多少 fC
    ports = {q["net"] for q in read_def(final("def", "*.def")).ports.values() if q["dir"] == "OUTPUT"}
    todo: list[tuple[list, float, float, float]] = []      # (翻转, 每次充电 fC, 每次内部 fC, 全摆幅要多久 ns)
    switch = inside = 0.0
    for name, n in nets.items():
        moves = ev.get(name)
        if not moves:
            continue
        c = n["c"] + sum(caps.get((cell, pin), 0.0) for _, cell, pin in n["loads"]) + (33.442 if name in ports else 0.0)      # fF；最后一项是约束里写的引脚负载
        drv = n["drv"][0] if n["drv"] else None
        up, down = slew.get(drv, (0.1, 0.1))
        e = sum(each.get(i, 0.0) for i in {inst for inst, _, _ in n["loads"]} | {drv})
        todo.append((moves, c * VDD, e, (up / 0.6, down / 0.6)))
        switch += c * VDD * len(moves) / 2 * VDD
        inside += e * len(moves) * VDD
    for inst, clk in clocked.items():                      # 触发器内部的能量跟着时钟脚走：时钟一动，就在后面 0.2 ns 里花掉
        moves = ev.get(clk)
        if moves and inst in p:
            e = p[inst][0] * end * 1e6 / len(moves) / VDD
            todo.append((moves, 0.0, e, None))
            inside += e * len(moves) * VDD
    sta = [float(x) for x in re.search(r"^Total\s+(.*)", (B / "p_vcd_total.txt").read_text(), re.M)[1].split()[:4]]
    print(f"对上 {sum(1 for n in nets if n in ev):,} / {len(nets):,} 条线，仿真 {end:.0f} ns")
    print(f"  充放连线和引脚：自己数的 {switch / end * 1e-3:.3f} mW，OpenSTA {sta[1] * 1e3:.3f} mW；单元内部 {inside / end * 1e-3:.3f} mW，OpenSTA {sta[0] * 1e3:.3f} mW")
    last = int((end - FIRST) // PERIOD) - 2                # 停机前后的几拍不算
    cyc: dict[int, tuple[Wave, Wave]] = {}
    for moves, q, e, ramp in todo:
        for t, v in moves:
            k = int((t - FIRST) // PERIOD)
            if not SKIP <= k < last:
                continue
            w = cyc.get(k)
            if w is None:
                w = cyc[k] = (Wave(), Wave())
            u = t - FIRST                                  # 从这个周期的上升沿算起
            a, b = (u, u + 0.2) if ramp is None else (u - ramp[not v] / 2, u + ramp[not v] / 2)
            if e:
                w[0].add(a, b, e)
                w[1].add(a, b, e)
            if q:
                w[0 if v else 1].add(a, b, q)
    n = round(PERIOD / STEP)
    flat = {k: (w[0].amps(), w[1].amps()) for k, w in cyc.items()}
    mean = [[sum(f[s][i] for f in flat.values()) / len(flat) for i in range(n)] for s in (0, 1)]
    win = round(0.5 / STEP)

    def peak(v: list[float]) -> float:                     # 任意 0.5 ns 里搬得最多的电荷，pC
        s = best = sum(v[:win])
        for i in range(n):
            s += v[(i + win) % n] - v[i]
            best = max(best, s)
        return best * STEP * 1e-3
    worst = max(flat, key=lambda k: peak(flat[k][0]))
    with open(DATA / "rv32_current.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_ns", "vdd_mean_mA", "vss_mean_mA", "vdd_worst_mA", "vss_worst_mA"])
        for i in range(n):
            w.writerow([f"{i * STEP:.2f}", *(f"{v[i] * 1e-3:.3f}" for v in (*mean, *flat[worst]))])
    print(f"  第 {SKIP} 到 {last - 1} 个周期：平均每个周期从电源取 {sum(mean[0]) * STEP * 1e-3:.1f} pC（{sum(mean[0]) / n * 1e-3:.2f} mA）；任意 0.5 ns 里最多 {peak(mean[0]):.1f} pC，波形最高 {max(mean[0]) * 1e-3:.0f} mA")
    print(f"  最忙的 0.5 ns 在第 {worst} 个周期：{peak(flat[worst][0]):.1f} pC，波形最高 {max(flat[worst][0]) * 1e-3:.0f} mA，那个周期一共 {sum(flat[worst][0]) * STEP * 1e-3:.1f} pC → rv32_current.csv")


# ───────────────────────────────── 静止的逻辑也是电容 ─────────────────────────────────
def cellcap() -> None:
    """手头有提取网表的 13 个单元，输入的每一种取值各量一次：电源和地之间有多大电容。再按整片的面积折算。"""
    sys.path.insert(0, str(ROOT / "asic" / "spice"))
    import itertools

    import cells

    from ng import text
    lef = read_lef(SC / "lef" / "sky130_fd_sc_hd.lef")
    d = read_def(final("def", "*.def"))
    read_lef(SC / "lef" / "sky130_ef_sc_hd.lef", lef)
    rows = []
    for name in cells.names():
        net = cells.cell(name)
        pins = next(t.split()[2:] for t in net.splitlines() if t.startswith(f".subckt {cells.LIBNAME}{name} "))
        ins = [q for q in pins if q not in ("VNB", "VPB", "VPWR", "VGND", "X", "Y", "Q", "GCLK")]
        deck, ctl = [f"* {name}", '.include "../../.tools/pdk/sky130_spice/models_tt.spice"', ".temp 25", net], ["ac lin 1 10meg 10meg"]
        for k, state in enumerate(itertools.product("01", repeat=len(ins))):
            val = dict(zip(ins, state))
            node = {"VNB": "0", "VGND": "0", "VPB": f"p{k}", "VPWR": f"p{k}"}
            deck += [f"v{k} p{k} 0 dc 1.8 ac 1", f"x{k} " + " ".join(node.get(q) or ({"0": "0", "1": f"p{k}"}[val[q]] if q in val else f"o{k}") for q in pins) + f" {cells.LIBNAME}{name}"]
            ctl += [f"let c{k} = -imag(i(v{k}))/(2*pi*10meg)", f"print c{k}"]
        r = text("\n".join([*deck, ".control", *ctl, ".endc", ".end", ""]), "cellcap")
        c = [v * 1e15 for k, v in sorted(r.meas.items()) if re.fullmatch(r"c\d+", k)]
        m = lef.macros[cells.LIBNAME + name]
        rows.append([name, f"{m.w * m.h:.3f}", f"{sum(c) / len(c):.2f}", f"{min(c):.2f}", f"{max(c):.2f}"])
        print("  ", *rows[-1])
    with open(DATA / "cellcap.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cell", "area_um2", "mean_fF", "min_fF", "max_fF"])
        w.writerows(rows)
    count: dict[str, int] = defaultdict(int)
    area: dict[str, float] = defaultdict(float)
    for i in d.insts.values():
        short = i.cell.split("__")[1]
        kind = short if short.startswith("decap") else "fill" if short.startswith(("fill", "tapvpwrvgnd")) else "logic"
        count[kind] += 1
        area[kind] += lef.macros[i.cell].w * lef.macros[i.cell].h
    leak = dict(re.findall(r'cell \("sky130_fd_sc_hd__(\w+)"\).*?cell_leakage_power : ([\d.e+-]+);', LIB.read_text(), re.S))
    p = inst_power((B / "p_inst.txt").read_text())
    with open(DATA / "rv32_area.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["kind", "count", "area_um2", "leakage_nW"])
        for k in sorted(count):
            w.writerow([k, count[k], f"{area[k]:.0f}", f"{count[k] * float(leak[k]):.2f}" if k in leak else f"{sum(v[2] for v in p.values()) * 1e9:.2f}" if k == "logic" else ""])
            print("  ", k, count[k], round(area[k]))


# ───────────────────────────────── 电压低一点，关键路径慢多少 ─────────────────────────────────
def opensta(name: str, lib: str, spef: Path, body: str) -> str:
    """最后的网表，换一个工艺库、换一份线的电阻电容，直接问 OpenSTA。"""
    tcl = B / f"{name}.tcl"
    tcl.write_text(f"""read_liberty {{{SC / 'lib' / f'sky130_fd_sc_hd__{lib}.lib'}}}
read_verilog {{{final('nl', '*.nl.v')}}}
link_design rv32_top
read_sdc {{{final('sdc', '*.sdc')}}}
read_spef {{{spef}}}
set_propagated_clock [all_clocks]
{body}
exit
""")
    r = subprocess.run([str(VENV / "bin" / "sta"), "-exit", "-no_splash", str(tcl)], env=native_env(2), cwd=B, capture_output=True, text=True)
    if r.returncode:
        sys.exit("OpenSTA 出错：\n" + (r.stdout + r.stderr)[-1800:])
    return r.stdout + r.stderr


SLOWEST = """set p [lindex [find_timing_paths -from [all_registers -clock_pins] -to [all_registers -data_pins] -path_delay max] 0]
puts "SLACK [get_property $p slack] [get_full_name [get_property $p startpoint]] [get_full_name [get_property $p endpoint]]"
set h [lindex [find_timing_paths -from [all_registers -clock_pins] -to [all_registers -data_pins] -path_delay min] 0]
puts "HOLD [get_property $h slack]"
"""


ANY = """set w [lindex [find_timing_paths -path_delay max] 0]
puts "ALL [get_property $w slack] [get_full_name [get_property $w startpoint]] [get_full_name [get_property $w endpoint]]"
"""


def volts() -> None:
    """触发器到触发器最慢的那条路，在同一个工艺角、同一个温度下，换几种电源电压。工艺库自带这几份。"""
    rows = []
    for corner, temp, vs in (("ss", "n40C", ("1v28", "1v35", "1v40", "1v44", "1v60", "1v76")), ("ss", "100C", ("1v40", "1v60")), ("ff", "n40C", ("1v56", "1v65", "1v76", "1v95"))):
        for v in vs:
            out = opensta("volts", f"{corner}_{temp}_{v}", final("spef", "*.spef", "nom"), SLOWEST)
            slack = float(re.search(r"^SLACK (\S+)", out, re.M)[1])
            rows.append([corner, temp.replace("n", "-").replace("C", ""), v.replace("v", "."), f"{20 - slack:.3f}"])
            print("  ", *rows[-1])
    with open(DATA / "rv32_volts.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["corner", "temp_C", "volt", "min_period_ns"])
        w.writerows(rows)


def scaled(src: Path, dst: Path, factor) -> None:
    """抄一份 SPEF，把每个耦合电容乘上 factor(这条线, 邻居)。OpenSTA 自带的选项 -coupling_reduction_factor
    在装的这个版本里只分 0 和不是 0（0.5、1、2 量出来的电容一样），所以自己乘。"""
    names, me, cap = {}, "", False
    with open(src, encoding="utf-8") as f, open(dst, "w", encoding="utf-8") as g:
        for line in f:
            if line[0] == "*":
                w = line.split()
                if w[0][1:].isdigit() and len(w) == 2:
                    names[w[0]] = w[1].replace("\\", "")
                elif w[0] == "*D_NET":
                    me = names.get(w[1], w[1])
                cap = w[0] == "*CAP" or (cap and w[0][1:].isdigit())
            elif cap and line[0].isdigit():
                w = line.split()
                if len(w) == 4:
                    n1, n2 = (names.get(q.partition(":")[0], q.partition(":")[0]) for q in w[1:3])
                    k = factor(me, n2 if n1 == me else n1)
                    line = f"{w[0]} {w[1]} {w[2]} {float(w[3]) * k:.8g}\n"
            g.write(line)


WINDOWS = """foreach p [get_pins -of_objects [get_cells *] -filter direction==output] {
    set n [get_nets -of_objects $p]
    if {$n != "" && $n != "NULL"} { puts "WIN [get_full_name $n] [get_property $p arrival_min_rise] [get_property $p arrival_max_rise] [get_property $p arrival_min_fall] [get_property $p arrival_max_fall] [get_property $p slew_max] [get_property $p slack_max]" }
}
"""


def windows(out: str) -> dict[str, tuple[float, ...]]:
    """每条线：上升最早、最晚，下降最早、最晚，转换时间，余量（纳秒）。"""
    r = {}
    for m in re.finditer(r"^WIN (\S+) (\S+) (\S+) (\S+) (\S+) (\S+) (\S+)", out, re.M):
        try:
            r[m[1].replace("\\", "")] = tuple(float(x) for x in m.groups()[1:])
        except ValueError:
            pass
    return r


def miller() -> None:
    """耦合电容乘以 0、1、2、3 再接到地，最慢的路和保持时间各变成多少；再看只给“可能同时动”的邻居乘 2 是多少。"""
    rows, tmp = [], B / "scaled.spef"
    for lib, spef in (("ss_100C_1v60", "max"), ("tt_025C_1v80", "nom"), ("ff_n40C_1v95", "min")):
        src = final("spef", "*.spef", spef)

        def run(factor) -> tuple[str, str, str, str]:
            """触发器之间最慢的路要多长的周期、保持时间的余量、全部的路里（连进出芯片的）最差的余量、OpenSTA 的原文。"""
            scaled(src, tmp, factor)
            out = opensta("miller", lib, tmp, SLOWEST + ANY + WINDOWS)
            slack, hold, every = (float(re.search(rf"^{k} (\S+)", out, re.M)[1]) for k in ("SLACK", "HOLD", "ALL"))
            return f"{20 - slack:.3f}", f"{hold:.3f}", f"{every:.3f}", out
        seen = {}
        for k in (0, 1, 2, 3):
            per, hold, every, seen[k] = run(lambda v, a, k=k: k)
            rows.append([f"{spef}_{lib}", k, per, hold, every, ""])
            print("  ", *rows[-1])
        # 窗口：最早用乘 0 的结果，最晚用乘 2 的结果，这样窗口最宽；重叠的才乘 2，重算，直到不再变
        early, late, last = windows(seen[0]), windows(seen[2]), None
        nets = read_spef(src)
        for turn in range(1, 6):
            def meets(v: str, a: str) -> bool:             # 一个上升、另一个下降，有没有可能碰在一起
                if v not in late or a not in late or v not in early or a not in early:
                    return a in nets                       # 从端口进来的线没有窗口：按最坏的算
                pad = (late[v][4] + late[a][4]) / 0.6 / 2
                return any(early[v][i] - pad <= late[a][j + 1] and early[a][j] - pad <= late[v][i + 1] for i, j in ((0, 2), (2, 0)))
            hit = {(v, a) for v, n in nets.items() for a in n["near"] if meets(v, a)}
            share = sum(n["near"][a] for v, n in nets.items() for a in n["near"] if (v, a) in hit) / sum(n["cc"] for n in nets.values())
            per, hold, every, out = run(lambda v, a: 2 if (v, a) in hit else 1)
            print(f"   第 {turn} 轮：{share * 100:.1f}% 的耦合电容两边可能同时动，最短周期 {per} ns，全部的路最差余量 {every} ns")
            late = windows(out)
            if hit == last:
                break
            last = hit
        rows.append([f"{spef}_{lib}", "window", per, "", every, f"{share:.3f}"])
    tmp.unlink()
    with open(DATA / "rv32_miller.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["corner", "factor", "min_period_ns", "hold_slack_ns", "all_setup_slack_ns", "share_overlapping"])
        w.writerows(rows)


def wirecap() -> None:
    """PDK 里现成的两份线电容：OpenRCX 的查找表（下面只有衬底的那一档），magic 的侧壁公式 k ÷（线距 + a）。最后一行线距是旁边没有邻居。"""
    tech = PDK_ROOT / PDK / "libs.tech"
    rcx = (tech / "librelane" / "rules.openrcx.sky130A.nom.calibre").read_text()
    mag = (tech / "magic" / "sky130A-extract.tech").read_text()
    rows = []
    for number, layer in ((3, "met2"), (5, "met4")):
        block = rcx[rcx.index(f"Metal {number} OVER 0\n"):]
        head = re.search(r"DIST count \d+ width ([\d.]+)", block)
        k, a = map(float, re.search(rf"defaultsidewall\s+all\w+ metal{layer[-1]}\s+([\d.]+)\s+(-?[\d.]+)", mag).groups())
        for t in block[head.end():block.index("END DIST")].strip().splitlines():
            s, cc, rest, _ = map(float, t.split())
            rows.append([layer, head[1], f"{s:g}", f"{cc * 1000:.4f}", f"{rest * 1000:.4f}", f"{k / (s + a) / 1000:.4f}" if cc else ""])
    with open(DATA / "wirecap.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["layer", "width_um", "space_um", "rcx_couple_fF", "rcx_rest_fF", "magic_couple_fF"])
        w.writerows(rows)
    print(f"wirecap.csv：{len(rows)} 行")


# ───────────────────────────────── 报告和一对一对的线 ─────────────────────────────────
def report() -> None:
    """LibreLane 的 metrics.json 里和线有关的那几项，再加上最慢的转换时间、最重的负载是多少。"""
    import json
    m = json.loads((RUN / "final" / "metrics.json").read_text())
    want = ["timing__setup__ws", "timing__hold__ws", "design__max_slew_violation__count", "design__max_cap_violation__count", "design__max_fanout_violation__count", "antenna__violating__nets",
            "route__wirelength", "route__wirelength__max", "route__vias", "route__vias__singlecut", "route__drc_errors", "ir__drop__worst", "ir__drop__avg"]
    rows = [[k, m[k]] for k in want]
    out = opensta("report", "ss_100C_1v60", final("spef", "*.spef", "max"), "report_check_types -max_slew -max_capacitance -max_fanout -violators -format end -digits 4")
    kind = ""
    for t in out.splitlines():
        if t.startswith("max "):
            kind, best = t.split()[1], None
        w = t.split()
        if kind and len(w) >= 4 and re.fullmatch(r"[\d.]+", w[1]) and best is None:      # 每一组的第一行就是最糟的
            best = w
            rows += [[f"worst_{kind}_pin", w[0]], [f"worst_{kind}", w[2]], [f"limit_{kind}", w[1]]]
    with open(DATA / "rv32_report.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["key", "value"])
        w.writerows(rows)
    for r in rows:
        print("  ", *r)
    other = BUILD / "soc" / "run" / "final" / "metrics.json"     # 练习里用：另一份版图的同一份报告
    if other.exists():
        m = json.loads(other.read_text())
        with open(DATA / "soc_report.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["key", "value"])
            w.writerows([k, m[k]] for k in [*want, "clock__skew__worst_hold", "design__instance__count", "design__die__area", "power__total"] if k in m)


def pairs() -> None:
    """慢工艺角（max_ss_100C_1v60）：每一对挨着走的线之间的电容、两边各在什么时候可能动、受害一方的余量，以及它的驱动单元每多 1 fF 慢几皮秒。"""
    sys.path.insert(0, str(ROOT / "asic" / "spice"))
    from spicelib import groups, lib_cell, lut
    src = final("spef", "*.spef", "max")
    nets, win = read_spef(src), windows(opensta("pairs", "ss_100C_1v60", src, SLOWEST + WINDOWS))
    memo: dict[str, float] = {}

    def slope(cell: str) -> float:
        """ps/fF：延迟表最后两列之间的斜率，取几张表里最大的（ns/pF 就是 ps/fF）。"""
        if cell not in memo:
            best = 0.0
            for tab in [g for k in ("cell_rise", "cell_fall") for g in groups(lib_cell(cell, "ss"), k)]:
                _, load, v = lut(tab)
                best = max(best, (v[3][-2] - v[3][-3]) / (load[-2] - load[-3]))
            memo[cell] = best
        return memo[cell]
    rows = []
    for v, n in nets.items():
        if v not in win or not n["drv"]:
            continue
        s = slope(n["drv"][1].replace("sky130_fd_sc_hd__", ""))
        a = win[v]
        for other, c in n["near"].items():
            if other in win and c >= 1.5 and a[5] < 6:
                b = win[other]
                rows.append([v, other, f"{c:.2f}", f"{s:.2f}", f"{min(a[0], a[2]):.3f}", f"{max(a[1], a[3]):.3f}", f"{min(b[0], b[2]):.3f}", f"{max(b[1], b[3]):.3f}", f"{a[5]:.3f}"])
    rows.sort(key=lambda r: float(r[8]) - float(r[2]) * float(r[3]) / 1000)
    with open(DATA / "rv32_pairs.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["victim", "neighbour", "couple_fF", "ps_per_fF", "victim_from_ns", "victim_to_ns", "neighbour_from_ns", "neighbour_to_ns", "slack_ns"])
        w.writerows(rows[:1500])
    print(f"rv32_pairs.csv：{len(rows):,} 对，留下 {min(1500, len(rows)):,} 对")
    for r in rows[:25]:
        print("  ", *r, "+%.0f ps" % (float(r[2]) * float(r[3])), "重叠" if float(r[4]) <= float(r[7]) and float(r[6]) <= float(r[5]) else "错开")


# ───────────────────────────────── 耦合电容 ─────────────────────────────────
def coupling() -> None:
    nets, caps, d = read_spef(final("spef", "*.spef", "nom")), pin_caps(), read_def(final("def", "*.def"))
    length = {n: d.um(sum(abs(s.x1 - s.x0) + abs(s.y1 - s.y0) for s in net.segs if not s.via and s.w >= 0)) for n, net in d.nets.items()}
    share = sorted((n["cc"] / n["c"], k) for k, n in nets.items() if n["c"] > 0)
    tot, cc = sum(n["c"] for n in nets.values()), sum(n["cc"] for n in nets.values())
    pins = sum(caps.get((c, p), 0) for n in nets.values() for _, c, p in n["loads"])
    print(f"{len(nets):,} 条线，线的电容合计 {tot / 1000:.1f} pF，其中和邻居之间的 {cc / 1000:.1f} pF（{cc / tot * 100:.1f}%）；输入脚 {pins / 1000:.1f} pF")
    hist = [0] * 20
    for s, _ in share:
        hist[min(19, int(s * 20))] += 1
    with open(DATA / "rv32_share.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["share_from", "nets"])
        w.writerows([f"{k / 20:.2f}", n] for k, n in enumerate(hist))
    # 一对邻居：两边互相之间的电容，占受害一方全部负载（线加输入脚）的几成
    rows = []
    for k, n in nets.items():
        load = n["c"] + sum(caps.get((c, p), 0) for _, c, p in n["loads"])
        for other, v in n["near"].items():
            if other in nets and v >= 2.0:
                rows.append([k, other, f"{length.get(k, 0):.1f}", f"{length.get(other, 0):.1f}", f"{load:.2f}", f"{v:.2f}", f"{v / load:.3f}", f"{n['r']:.0f}",
                             (n["drv"] or ("", "port", ""))[1].replace("sky130_fd_sc_hd__", ""), (nets[other]["drv"] or ("", "port", ""))[1].replace("sky130_fd_sc_hd__", "")])
    rows.sort(key=lambda r: -float(r[5]))
    print(f"互相之间超过 2 fF 的有 {len(rows):,} 对（两边各算一次）；最大的几对：")
    for r in rows[:6]:
        print("  ", *r)
    with open(DATA / "rv32_top.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["victim", "aggressor", "victim_um", "aggressor_um", "victim_load_fF", "coupling_fF", "share", "victim_ohm", "victim_driver", "aggressor_driver"])
        w.writerows(rows[:40])
    with open(DATA / "rv32_wire.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["key", "value"])
        w.writerows([["nets", len(nets)], ["length_um", round(sum(length.values()))], ["ground_pF", f"{(tot - cc) / 1000:.2f}"], ["couple_pF", f"{cc / 1000:.2f}"], ["pins_pF", f"{pins / 1000:.2f}"]])


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if not finished("rv32"):
        print("还没有处理器的版图，跳过（data/ 里的结果不变）。要重新取：先在 asic/gds 里 make gds D=rv32")
        return 0
    B.mkdir(exist_ok=True)
    DATA.mkdir(exist_ok=True)
    jobs = {"grid": grid, "current": current, "cellcap": cellcap, "volts": volts, "miller": miller, "wirecap": wirecap, "report": report, "pairs": pairs, "coupling": coupling}
    for name in (jobs if argv[0] == "all" else argv):
        jobs[name]()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

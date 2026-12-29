#!/usr/bin/env python3
"""用自己的存储单元做寄存器堆的版图。

    python3 rf_array.py tool 行数 [rc]            摆放全交给工具：同样的网表、同样的引脚。井抽头用手工版的那几列：
                                                  工具自己放的抽头每 56 格断开一次，一段里只放得下一个 36 格的单元，填不满
    python3 rf_array.py hand [--low 3] …          存储和读口排成整齐的 32 行，译码和驱动放在下面几行，由局部搜索摆

一位占一行，从左到右：

    延迟、D 的驱动 │抽│ bank 0 │抽│ bank 0 │抽│ 二选一 ×2 │ bank 1 │抽│ bank 1 │抽│ 二选一、出口 ×2 │抽│ bank 2 … 二选一 ×2 … bank 3 │抽

每个 bank 是两个单元，八个字。选择线和写脉冲从下面的驱动一直线竖着穿过 32 行；数据线和位线横着走，只有一行长。
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys

import own
import cellnet as C
import judge as J
import place as P
import pnr
import rf_own
from pnr import ROW, SITE, widths

ENV = "\nset_input_delay 0.35 -clock c [all_inputs -no_clocks]\nset_output_delay 0.10 -clock c [all_outputs]"


CUT = "\nset sta_dynamic_loop_breaking 1"            # 对手的一位是两个咬在一起的门，是个环。工具自己剪开的地方正好在“写 0”要走的路上，那条路就没有人看了；这个开关让它把两边都算到


class Array(P.Block):
    """钉住整齐的部分，只让驱动和译码动。"""

    def __init__(self, m: dict, rows: int, sites: int, pins: dict, taps: list, fixed: dict):
        keep, P.taps = P.taps, lambda *_: taps
        try:
            super().__init__(m, rows, sites, pins=pins, clock="clk", fixed=fixed)
        finally:
            P.taps = keep

    def filled(self) -> float:
        w = widths()
        return sum(w[c["type"]] for c in self.m["cells"].values()) / (self.rows * self.sites - len(self.taps))

    def case(self, name: str, **more) -> dict:
        return super().case(name, taps=self.taps, **more)


WORD = ("ra1", "q", "n", "rb1")                                                # 对手的一位：读口 A、两个存储门、读口 B


def words(b: int, h: int, c: int, order: str, flip: str) -> list[tuple]:
    """对手那一份里，第 b 位、第 h 个 bank 的第 c 组四个字：[(实例或 "T", 翻不翻)]。每两个字一个井抽头。"""
    out = []
    for i in range(4):
        w = 8 * h + 4 * c + i
        for o, f in zip(order, flip):
            r = WORD[int(o)]
            if w or r in ("ra1", "rb1"):
                out.append((f"{r}_w{w}_b{b}", int(f)))
        if i % 2:
            out.append(("T", 0))
    return out[:-1]                                                            # 最后一个抽头由外面放


def arrange(m: dict, where: dict, low: int = 3, extra: int = 0, order: str = "0123", flip: str = "0000") -> Array:
    lib = "m_b0_h0_c0" not in m["cells"]
    w = widths()
    wid = lambda i: 1 if i == "T" else w[m["cells"][i]["type"]]
    fixed, taps, sites, col = {}, [], 0, {}
    for b in range(32):
        x, row = 0, low + b
        line = [*([f"din_b{b}"] if f"din_b{b}" in m["cells"] else []), f"dn_b{b}", f"d_b{b}", "T", f"m_b{b}_h0_c0", "T", f"m_b{b}_h0_c1", "T", f"m_b{b}_h1_c0", "T", f"m_b{b}_h1_c1", "T", f"mux_b{b}_p0", f"z_b{b}_p0", f"z_b{b}_p1", f"mux_b{b}_p1", "T",
                f"m_b{b}_h2_c0", "T", f"m_b{b}_h2_c1", "T", f"m_b{b}_h3_c0", "T", f"m_b{b}_h3_c1", "T"]
        if f"mx_b{b}_p0_s0" in m["cells"]:                                       # 二选一夹在两个 bank 中间，位线到这里就停
            for h, s in ((1, 0), (3, 1)):
                k = line.index(f"m_b{b}_h{h}_c0")
                line[k:k] = [f"mx_b{b}_p0_s{s}", f"mx_b{b}_p1_s{s}"]
        if lib:
            line = [y for i in line for y in (words(b, int(i[-4]), int(i[-1]), order, flip) if i.startswith("m_b") else [(i, 0)])]
        else:
            line = [(i, 0) for i in line]
        for i, f in line:
            if i == "T":
                taps.append((row, x))
            else:
                fixed[i] = (row, x, f)
                role, _, more = f"{i}_".partition(f"_b{b}_")                      # m_b7_h1_c0 → m_h1_c0：每一行都在同一列
                more = "_" + more[:-1] if more else ""
                col[role + more] = x + wid(i) / 2
            x += wid(i)
        sites = max(sites, x)
    sites += extra
    first = [s for r, s in taps if r == low]
    taps += [(r, s) for r in range(low) for s in first[::1]]
    # 驱动的愿望：正对着自己要推的那一列
    wish = {}
    for i, a in where.items():
        if i in fixed or i not in m["cells"]:
            continue
        r = a["role"]
        if lib and r in ("seln", "g"):
            k = 8 * a["h"] + a["x"] if r == "seln" else a["w"]
            wish[i] = (low - 1, col[f"{('rb1' if a['p'] else 'ra1') if r == 'seln' else 'q'}_w{k}"], 0)
        elif r in ("sel", "seln"):
            wish[i] = (low - 1 - (r == "seln"), col[f"m_h{a['h']}_c{a['x'] >> 2}"] + ((a["x"] & 3) - 1.5) * 9 + (3 if a["p"] else -3), 0)
        elif r == "g":
            wish[i] = (low - 1, col[f"m_h{a['w'] >> 3}_c{(a['w'] >> 2) & 1}"] + ((a["w"] & 3) - 1.5) * 9, 0)
        elif r == "grp":
            wish[i] = (0, col[f"q_w{8 * a['h'] + 4}" if lib else f"m_h{a['h']}_c0"] + (0 if lib else 18), 0)
        elif r == "s" and a["i"] < 2 and f"mx_p{a['p']}_s{a['i']}" in col:
            wish[i] = (low - 1, col[f"mx_p{a['p']}_s{a['i']}"], 0)
        elif r in ("s", "iz", "nz", "nz0"):
            wish[i] = (low - 1, col["mux_p0"] if a["p"] == 0 else col["mux_p1"], 0)
        else:
            wish[i] = (0, sites / 2, 0)
    for i in m["cells"]:
        if i not in fixed and i not in wish:
            wish[i] = (0, sites / 2, 0)
    rows = 32 + low
    ctl = [f"raddr1[{k}]" for k in range(5)] + ["we"] + [f"waddr[{k}]" for k in range(5)] + ["clk"] + [f"raddr2[{k}]" for k in range(5)]
    pins = {"left": own.slots(rows, {f"wdata[{b}]": low + b + 0.5 for b in range(32)}), "bottom": own.slots(sites // 2, {n: sites / 4 + 4 * (k - 8) for k, n in enumerate(ctl)}),
            "right": own.slots(2 * rows, {f"rdata{p + 1}[{b}]": 2 * (low + b) + p + 0.5 for b in range(32) for p in (0, 1)})}
    a = Array(m, rows, sites, pins, taps, fixed)
    a.wish = wish
    return a


def tool(rows: int, rc: str = "lef", size: dict | None = None, **more) -> dict:
    m, where = rf_own.build(**(size or {}))
    a = arrange(m, where, rows - 32)
    a.start()
    free, rc = rc == "loose", "lef" if rc == "loose" else rc                 # loose：不做 improve_placement，它把单元往一起拉，线多的地方就挤死了
    case = a.case(f"handcell_rf_tool_r{rows}_{'loose' if free else rc}", period=5000, cts="own", sdc=ENV, activity=0.1, iters=40, rc=rc, repair=False, density=min(0.98, a.filled() + 0.03), tight=True, **more)
    case.pop("place")
    if free:
        case["improve"] = False
    print(f"{case['name']}：{a.rows} 行 × {a.sites} 格 = {a.sites * SITE * a.rows * ROW:.0f} µm²，填 {100 * a.filled():.0f}%", flush=True)
    return own.route(case)


def shortest(m: dict, where: dict, low: int) -> tuple[str, str]:
    """对手的一位里四个单元的次序和左右翻，24 × 16 种全试一遍，挑整齐部分线最短的。"""
    import itertools
    got = []
    for order in map("".join, itertools.permutations("0123")):
        for flip in map("".join, itertools.product("01", repeat=4)):
            a = arrange(m, where, low, 0, order, flip)
            nets: dict = {}
            for i, (r, _, _) in a.fixed.items():
                if r in (low + 4, low + 5):                                    # 每一行都一样，看两行就够
                    for q, (b,) in m["cells"][i]["connections"].items():
                        nets.setdefault(b, []).append(a.pin(i, q))
            got.append((sum(max(x for x, _ in v) - min(x for x, _ in v) + max(y for _, y in v) - min(y for _, y in v) for v in nets.values()), order, flip))
    print(f"一位里四个单元的次序：384 种，两行的线长 {max(got)[0]:.0f} – {min(got)[0]:.0f} µm，用最短的 {min(got)[1]}，左右翻 {min(got)[2]}", flush=True)
    return min(got)[1:]


def hand(name: str, low: int = 3, extra: int = 0, moves: int = 6_000_000, seed: int = 1, size: dict | None = None, dry: bool = False, bit: str = "own", **more) -> dict:
    m, where = rf_own.build(bit, **(size or {}))
    a = arrange(m, where, low, extra, *(shortest(m, where, low) if bit == "lib" else ()))
    print(f"{len(a.m['cells'])} 个单元，{a.rows} 行 × {a.sites} 格 = {a.sites * SITE:.1f} × {a.rows * ROW:.1f} µm = {a.sites * SITE * a.rows * ROW:.0f} µm²；整齐部分以外填了 {100 * a.filling():.0f}%", flush=True)
    a.start()
    before = a.wire()
    a.search(moves, 10.0, 0.05, seed)
    print(f"半周长合计 {before / 1000:.1f} → {a.wire() / 1000:.1f} mm", flush=True)
    if dry:
        return {}
    return own.route(a.case(name, period=4000, cts="own", sdc=ENV + (CUT if bit == "lib" else ""), activity=0.1, iters=40, **more))


def yardstick():
    """量时序的程序借下一章的（../place/rf_time.py），三种做法用同一把尺子。"""
    import importlib.util
    f = own.HERE.parent / "place" / "rf_time.py"
    sys.path.append(str(f.parent))                                              # 它还要用旁边的 twin.py；放在最后，免得同名的文件被它抢走
    spec = importlib.util.spec_from_file_location("rf_time", f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def bare(m: dict, name: str) -> str:
    """还没有布局的网表：一个没有连线电容的目录，也能量。"""
    d = pnr.OUT / name
    d.mkdir(parents=True, exist_ok=True)
    C.write(m, d / "out.v")
    (d / "run.tcl").write_text("link_design rf_hand\n", encoding="utf-8")
    return name


RACE = """read_liberty {lib}
read_verilog out.v
link_design rf_hand
{spef}
create_clock -name c -period 40 [get_ports clk]
set_propagated_clock [get_clocks c]
set_input_transition 0.1 [all_inputs]
set_input_delay 0 -clock c [all_inputs -no_clocks]
proc say {{what as inst pin}} {{
    puts "PIN $what $as $pin [get_property [get_cells $inst] ref_name]"
    report_arrival -digits 4 $inst/$pin
}}
proc gates {{what}} {{ foreach i [get_cells {{grp_h* g_w*}}] {{ foreach p {{A B}} {{ say $what [get_full_name $i] [get_full_name $i] $p }} }} }}
# 写脉冲什么时候关，只许时钟说了算：地址变了也会关掉它，可是那只会更早。把地址挪到很早以前去，不让它混进来
set_input_delay -10 -clock c [get_ports {{we waddr*}}]
foreach i [get_cells -quiet {{m_b* n_w* q_w*}}] {{
    set n [get_full_name $i]
    if {{[get_property $i ref_name] eq "hand__rf4r2_1"}} {{
        foreach k {{0 1 2 3}} {{ foreach p "W$k D DN" {{ say BIT ${{n}}_$k $n $p }} }}
    }} elseif {{[string match *a21oi* [get_property $i ref_name]]}} {{ foreach p {{A1 A2}} {{ say BIT $n $n $p }} }}
}}
gates SHUT
set_input_delay 0 -clock c [get_ports {{we waddr*}}]
gates OPEN
exit
"""


def race(y, name: str, corner: str) -> dict:
    """时钟升起，写脉冲要先关掉，新的数据、新的地址才许到。OpenSTA 的时钟门控检查在这里比错了沿（余量报出几十纳秒），所以把到达时间取出来自己减。
    比法用 rf_time.hold：新的东西来自最快的触发器，单元的负保持时间不算进余量里。"""
    d = pnr.OUT / name
    f = d / f"race_{corner}.tcl"
    f.write_text(RACE.format(lib=C.LIB[corner], spef="read_spef net.spef" if (d / "net.spef").exists() else ""), encoding="utf-8")
    exe = J.STA if J.STA.exists() else J.VENV_STA
    r = subprocess.run([str(exe), "-no_splash", "-exit", f.name], cwd=d, env=C.tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    f.with_suffix(".log").write_text(r.stdout + r.stderr, encoding="utf-8")
    got = y.hold(r.stdout, corner)
    if not {"race_data", "race_addr"} <= set(got):
        raise RuntimeError(f"{f.with_suffix('.log')} 里没有找齐数据和地址两种竞争：{got}")
    return got


def longest(log: str) -> str:
    """最慢的一条路上，哪一级花的时间最多，它推多重。"""
    path = log[log.index("PERIOD"):log.index("EDGE")]
    rows = re.findall(r"^ +([\d.]+) +([\d.]+) +([\d.]+) +[\d.]+ [\^v] (\S+) \((\S+)\)", path, re.M)
    if not rows:
        return "这条路从时钟脚直通到读口，报告里没有逐级列出"
    cap, _, delay, pin, ref = max(rows, key=lambda r: float(r[2]))
    return f"最慢的路上最久的一级：{pin}（{ref.replace('sky130_fd_sc_hd__', '')}）推 {1000 * float(cap):.0f} fF，{float(delay):.2f} ns"


def times(names: list[str], corners: str = "tt ss ff") -> None:
    y = yardstick()
    print(f"{'单位 ns':<19}角    读一次  clk 落下→读口  最短周期   保持余量：新数据  新地址  最险的在")
    for n in names:
        for c in corners.split():
            if c not in C.LIB or "hand" not in C.LIB[c].name:
                continue
            r = y.measure(n, c)
            if r["fall"] < 0:                                       # 自己的单元在工具眼里是锁存器，路从它的 W 脚算起，那把尺子的这一栏量不到；从最慢的路上取
                log = (pnr.OUT / n / f"time_{c}.log").read_text(encoding="utf-8")
                late = re.search(r"\(positive level-sensitive latch clocked by c'\)\nEndpoint: rdata.*?data arrival time", log, re.S)
                r["fall"] = float(re.search(r"([\d.]+)   data arrival time", late[0])[1]) - r["period"] / 2 if late else float("nan")
            r |= race(y, n, c)
            print(f"{n:<21}{c}{r['read']:>8.2f}{r['fall']:>14.2f}{r['period']:>12.2f}{r['race_data']:>18.3f}{r['race_addr']:>8.3f}  {r['worst']}")
        print("    tt，" + longest((pnr.OUT / n / "time_tt.log").read_text(encoding="utf-8")))


def table(names: list[str]) -> None:
    """几份布完线的寄存器堆摆在一起比：占地，三个工艺角的读延迟（地址到读口）和最短周期，最快的工艺角里最险的保持余量。"""
    import json
    y = yardstick()
    print(f"{'ns':<18}{'单元':>4}{'占地 µm²':>8}{'填充':>4}  读一次：tt    ss    ff  最短周期：tt    ss    ff  余量 ff 线 mm")
    for n in names:
        r = json.loads((pnr.OUT / n / "result.json").read_text(encoding="utf-8"))
        if "error" in r:
            print(f"{n:<18}  没有做成：{r['error']}")
            continue
        t = {c: y.measure(n, c) for c in ("tt", "ss", "ff")}
        net = (pnr.OUT / n / "out.v").read_text(encoding="utf-8")
        low = min(race(y, n, "ff")[k] for k in ("race_data", "race_addr")) if "grp_h0" in net else t["ff"]["race"]           # 两边的单元名字不同，比法是同一个函数
        read, period = ("".join(f"{t[c][k]:>6.2f}" for c in ("tt", "ss", "ff")) for k in ("read", "period"))
        print(f"{n:<18}{r['cells']:>6}{r['core']:>10.0f}{100 * r['util']:>5.0f}%     {read}       {period}{low:>+9.3f}{r['wire'] / 1000:>9.1f}", flush=True)


def passes(names: list[str]) -> None:
    """布线器每一遍做完，还剩几处冲突。从日志里抄出来，没有布完的也能看。"""
    import re
    for n in names:
        log = (pnr.OUT / n / "run.log").read_text(encoding="utf-8")
        got = re.findall(r"Completing 100% with (\d+) violations", log)
        half = re.findall(r"Completing (\d+)% with (\d+) violations", log)
        more = " " + ("，".join(got[:12]) + (f" … {got[-1]}" if len(got) > 12 else "") if got else f"第一遍还没有做完，到 {half[-1][0]}% 时已有 {half[-1][1]} 处" if half else "没有开始")
        print(f"{n}：每一遍布线以后还有几处冲突" + more)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("who", choices=["tool", "hand", "time", "bare", "sign", "table", "passes"])
    ap.add_argument("rest", nargs="*")
    ap.add_argument("--low", type=int, default=3)
    ap.add_argument("--extra", type=int, default=0)
    ap.add_argument("--name", default="handcell_rf_hand")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--lib", action="store_true", help="对手：同一个结构，每一位用库里的单元")
    ap.add_argument("--size", default="", help="例如 seln=inv_2,sel=inv_2")
    ap.add_argument("--threads", type=int, default=2)
    o = ap.parse_args()
    size = dict(x.split("=") for x in o.size.split(",") if x)
    if o.who == "time":
        times(o.rest)
        sys.exit(0)
    if o.who == "passes":
        passes(o.rest)
        sys.exit(0)
    if o.who == "table":
        table(o.rest)
        sys.exit(0)
    if o.who == "sign":
        bad = 0
        for n in o.rest:
            r = own.sign(n)
            bad += not r["good"]
            print(own.verdict(n, r), flush=True)
        sys.exit(bool(bad))
    if o.who == "bare":
        times([bare(rf_own.build(b, **size)[0], f"handcell_bare_{b}") for b in o.rest or ["own", "lib"]])
        sys.exit(0)
    r = tool(int(o.rest[0]), *o.rest[1:2], size=size, threads=o.threads) if o.who == "tool" else hand(o.name, o.low, o.extra, size=size, dry=o.dry, bit="lib" if o.lib else "own", threads=o.threads)
    if r:
        print(pnr.HEAD)
        print(pnr.line(r))
    sys.exit("error" in r)

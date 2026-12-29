#!/usr/bin/env python3
"""用自己的存储单元搭的寄存器堆对不对。

    python3 rf_check.py formal           证明：从任何对得上的状态出发，不管输入是什么，读口和 992 位存储都和 RTL 相同；每半个周期稳下来以后，每根位线上恰好有一个字在驱动
                                         前提：输入只在时钟上升沿以后变一次。--move 去掉这个前提，clk 是低的时候输入也会动：有反例
    python3 rf_check.py sim              门级网表仿真两万个周期（没有延迟）
    python3 rf_check.py sim 版图名       布线以后的网表，带上提取出来的延迟，tt、ss、ff 三个角
    python3 rf_check.py period 版图名    带着延迟仿真，周期一点一点缩短，看缩到多少开始读错；和静态时序算的最短周期比。
                                         两边对不上，就说明有一条路静态时序没有看见，或者 SDF 里有一段是 0
    --bug select | strobe | data | x0    故意弄坏一处，两样检查都必须能发现

两样检查里，单元都换成 out/hand.v 那样的逻辑模型。模型和晶体管是不是一回事，由 cells.py check（版图对网表）和 char_rf.py（真的写、真的读）负责。
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "asic/power")]
import own  # noqa: E402
import cellnet as C  # noqa: E402
import cellsim  # noqa: E402
import judge as J  # noqa: E402
import pnr  # noqa: E402
import rf_own  # noqa: E402
from env import tool_env  # noqa: E402

B = HERE / "build" / "check"
RTL = ROOT / "cpu/common/regfile.sv"


def sh(cmd: list, cwd: Path, ok: bool = True, limit: int = 3600) -> str:
    r = subprocess.run([str(x) for x in cmd], cwd=cwd, env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=limit)
    if ok and r.returncode:
        sys.exit(f"{cmd[0]} 出错：\n" + (r.stdout + r.stderr)[-1500:])
    return r.stdout + r.stderr


BUGS = {"bank": "停着的 bank 接错：第 2 个 bank 的开关接到了第 1 个上", "select": "一个单元里两个字的读选择接反", "strobe": "写脉冲绕过时钟", "data": "一位的 D 和 DN 接反", "x0": "读 x0 时没有强制成 0"}


def break_it(m: dict, bug: str) -> None:
    c = m["cells"]
    if bug == "select":
        k = c["m_b7_h1_c0"]["connections"]
        k["RA1"], k["RA2"], k["RAN1"], k["RAN2"] = k["RA2"], k["RA1"], k["RAN2"], k["RAN1"]
    elif bug == "bank":
        for p in (0, 1):
            for x in range(1, 8):
                c[f"seln_p{p}_h2_x{x}"]["connections"]["B"] = list(c["bk_p%d_h1" % p]["connections"]["Y"])
    elif bug == "strobe":
        c["grp_h1"]["connections"]["A"] = ["0"]
    elif bug == "data":
        for h in range(4):
            for x in range(2):
                k = c[f"m_b9_h{h}_c{x}"]["connections"]
                k["D"], k["DN"] = k["DN"], k["D"]
    elif bug == "x0":
        c["iz_p0"]["connections"]["A"] = list(c["g_w1"]["connections"]["A"])            # 接到写脉冲那一组的线上去，和 x0 没有关系了


def models(net: Path, out: Path, corner: str = "tt") -> None:
    cellsim.write(net, out, corner)
    text = out.read_text(encoding="utf-8")                          # .lib 里三态的条件写在另一处，公共的模型程序不认识，这里补上
    text = re.sub(r"module (sky130_fd_sc_hd__einvn_\d)\b.*?endmodule", r"module \1 (input A, input TE_B, output Z);\n    assign Z = TE_B ? 1'bz : ~A;\n    specify (A => Z) = (0, 0); (TE_B => Z) = (0, 0, 0, 0, 0, 0); endspecify\nendmodule", text, flags=re.S)
    out.write_text(text + (own.OUT / "hand.v").read_text(encoding="utf-8"), encoding="utf-8")


# ───────────── 证明 ─────────────
FV = """// 每走一步是半个周期。输入只在上升沿以后变一次，整个周期不动
module fv_rf #(parameter MOVE = 0) (input logic we_in, input logic [4:0] wa_in, ra1_in, ra2_in, input logic [31:0] wd_in);
    logic clk = 1'b1;
    logic t = 1'b1;                                            // MOVE：每半个周期走两步，输入在 clk 低的中间也会变一次
    logic we; logic [4:0] wa, ra1, ra2; logic [31:0] wd, a1, a2, b1, b2;
    logic [31:0][31:0] gold;
    logic [1023:0] hand;
    logic lines;                                               // 每根位线上恰好一个字，选择的两相互反，D 和 DN 互反
    always_ff @($global_clock) begin
        if (MOVE) t <= !t;
        if (t) clk <= !clk;
        if (!clk) begin we <= we_in; wa <= wa_in; ra1 <= ra1_in; ra2 <= ra2_in; wd <= wd_in; end
    end
    regfile #(.BYPASS (1'b1)) u_rtl (.clk (clk), .we (we), .waddr (wa), .wdata (wd), .raddr1 (ra1), .rdata1 (a1), .raddr2 (ra2), .rdata2 (a2), .st (gold));
    rf_hand u_net (.clk (clk), .we (we), .waddr (wa), .wdata (wd), .raddr1 (ra1), .rdata1 (b1), .raddr2 (ra2), .rdata2 (b2), .state (hand), .lines (lines));
    logic once = 1'b0;
    always_ff @($global_clock) once <= 1'b1;
    always_comb assert (lines);
    always_comb if (once && !clk) assert (a1 == b1 && a2 == b2);
    for (genvar i = 1; i < 32; i++) begin : g
        always_comb if (once) assert (hand[32 * i +: 32] == ((!clk && we && wa == i) ? wd : gold[i]));
                    else      assume (hand[32 * i +: 32] == gold[i]);
    end
endmodule
"""
# 证明用的单元模型：三态换成“选中的相或”，另外用 ok 说明这样换是成立的
FV_CELL = """module rf8 (input D, DN, input [7:0] W, RA, RAN, RB, RBN, output ZA, ZB, output [7:0] Q, output ok);
    reg [7:0] q;
    genvar k;
    generate for (k = 0; k < 8; k = k + 1) begin : word always @* if (W[k]) q[k] = D; end endgenerate
    assign Q = q, ZA = |(RA & ~q), ZB = |(RB & q);
    wire one_a = RA != 0 && (RA & (RA - 8'd1)) == 0, one_b = RB != 0 && (RB & (RB - 8'd1)) == 0;
    assign ok = one_a && one_b && RAN == ~RA && RBN == ~RB && DN == !D;
endmodule
"""


def formal(m: dict, move: bool = False) -> tuple[bool, str]:
    d = B / "formal"
    d.mkdir(parents=True, exist_ok=True)
    cells = {i: c for i, c in m["cells"].items() if c["type"] != rf_own.CELL}
    pairs, top = {}, max(b for c in m["cells"].values() for (b,) in c["connections"].values() if isinstance(b, int)) + 1
    state, oks = [None] * 1024, []
    text = [FV_CELL]
    keep = {**m, "cells": cells}
    ports = {**m["ports"]}
    # 把每两个单元（同一根位线上的八个字）接出去，外面补一个 rf8
    new_in, new_out, inst = [], [], []
    outs = {}
    for i, c in m["cells"].items():
        if c["type"] == rf_own.CELL:
            b, h, x = (int(v) for v in re.fullmatch(r"m_b(\d+)_h(\d+)_c(\d+)", i).groups())
            pairs.setdefault((b, h), {})[x] = c["connections"]
    for (b, h), two in sorted(pairs.items()):
        za, zb = two[0]["ZA"][0], two[0]["ZB"][0]
        if two[1]["ZA"][0] != za or two[1]["ZB"][0] != zb:
            return False, f"第 {b} 位 bank {h} 的两个单元不在同一根位线上"
        outs[(b, h)] = (za, zb)
        for x in (0, 1):
            if two[x]["D"] != two[0]["D"] or two[x]["DN"] != two[0]["DN"]:
                return False, f"第 {b} 位 bank {h} 的两个单元 D 不同"
    # 除了存储，其余的逻辑写成一个模块 core：位线从外面进来，选择线、写脉冲、数据线送出去
    zin = [z for k in sorted(outs) for z in outs[k]]
    sout: list = []
    for k in sorted(pairs):
        two = pairs[k]
        sout += [two[0]["D"][0], two[0]["DN"][0]] + [two[w >> 2][f"{p}{w & 3}"][0] for p in ("W", "RA", "RAN", "RB", "RBN") for w in range(8)]
    core = {**m, "top": "core", "cells": cells, "ports": {**ports, "zin": {"direction": "input", "bits": zin}, "sout": {"direction": "output", "bits": sout}}}
    core["netnames"] = {k: {"bits": p["bits"], "hide_name": 0} for k, p in core["ports"].items()}
    C.write(core, d / "core.v")
    cellsim.write(d / "core.v", d / "cells.v")
    t = (d / "cells.v").read_text(encoding="utf-8")
    (d / "cells.v").write_text(re.sub(r"specify.*?endspecify", "", re.sub(r"initial \w+ = 1'b0;", "", t), flags=re.S), encoding="utf-8")
    text += ["module rf_hand (input clk, we, input [4:0] waddr, input [31:0] wdata, input [4:0] raddr1, output [31:0] rdata1, input [4:0] raddr2, output [31:0] rdata2, output [1023:0] state, output lines);",
             f"    wire [{len(zin) - 1}:0] z; wire [{len(sout) - 1}:0] s; wire [{len(pairs) - 1}:0] ok; assign lines = &ok;",
             "    core u_core (.clk(clk), .we(we), .waddr(waddr), .wdata(wdata), .raddr1(raddr1), .rdata1(rdata1), .raddr2(raddr2), .rdata2(rdata2), .zin(z), .sout(s));"]
    for n, (b, h) in enumerate(sorted(pairs)):
        a = 42 * n
        q = f"q_{b}_{h}"
        text += [f"    wire [7:0] {q}; rf8 u_{b}_{h} (.D(s[{a}]), .DN(s[{a + 1}]), .W(s[{a + 9}:{a + 2}]), .RA(s[{a + 17}:{a + 10}]), .RAN(s[{a + 25}:{a + 18}]), .RB(s[{a + 33}:{a + 26}]), .RBN(s[{a + 41}:{a + 34}]), .ZA(z[{2 * n}]), .ZB(z[{2 * n + 1}]), .Q({q}), .ok(ok[{n}]));"]
        text += [f"    assign state[{32 * (8 * h + w) + b}] = {q}[{w}];" for w in range(8)]
    (d / "net.v").write_text("\n".join(text + ["endmodule", ""]), encoding="utf-8")
    rtl = RTL.read_text(encoding="utf-8")
    a = rtl.replace("    output logic [31:0] rdata2\n);", "    output logic [31:0] rdata2,\n    output logic [31:0][31:0] st\n);")
    k = a.rindex("endmodule")
    assert a != rtl
    (d / "regfile.sv").write_text(a[:k] + "    for (genvar i = 0; i < 32; i++) begin : g_st assign st[i] = regs[i]; end\n" + a[k:], encoding="utf-8")
    (d / "fv.sv").write_text(FV.replace("MOVE = 0", "MOVE = 1") if move else FV, encoding="utf-8")
    (d / "rf.sby").write_text("[options]\nmode prove\ndepth 4\nmulticlock on\n[engines]\nsmtbmc bitwuzla\n[script]\nread_verilog -formal -sv cells.v core.v net.v regfile.sv fv.sv\nprep -top fv_rf\nmemory_map\nopt -fast\n"
                               "[files]\ncells.v\ncore.v\nnet.v\nregfile.sv\nfv.sv\n", encoding="utf-8")
    log = sh(["sby", "-f", "rf.sby"], d, ok=False)
    if "DONE (PASS" in log:
        return True, "归纳法成立：读口和 992 位存储一直和 RTL 相同，每半个周期稳下来以后，256 根位线上都恰好有一个字在驱动"
    bad = re.search(r"[Aa]ssert failed in \S+: (\S+)", log)
    return False, f"找到反例，{bad[1] if bad else log.strip()[-300:]}"


# ───────────── 仿真 ─────────────
def simulate(net: Path, tag: str, sdf: Path | None = None, cycles: int = 20000, half: float = 2.0, tcq: float = 0.35, corner: str = "tt") -> str:
    d = B / f"sim_{tag}"
    d.mkdir(parents=True, exist_ok=True)
    models(net, d / "cells.v")
    if not sdf:                                                     # 没有延迟时，三态换手在同一时刻发生，把特征延迟全当作 0
        (d / "cells.v").write_text(re.sub(r"specify.*?endspecify", "", (d / "cells.v").read_text(encoding="utf-8"), flags=re.S), encoding="utf-8")
    (d / "tb.vvp").unlink(missing_ok=True)
    said = sh(["iverilog", "-g2012", *(["-gspecify", "-ginterconnect", "-Tmax", f'-DSDF="{sdf}"'] if sdf else []), f"-Ptb_rf.CYCLES={cycles}", "-s", "tb_rf", "-o", "tb.vvp", "cells.v", net, RTL, HERE / "tb/tb_rf.sv"], d)
    if not (d / "tb.vvp").exists():                                 # iverilog 的返回值是错误的个数，只有 8 位：正好 256 个错，返回 0
        sys.exit("iverilog 没有编译成功（返回值却是 0）：\n" + said[-1200:])
    out = sh(["vvp", "-n", "tb.vvp", f"+half={half}", f"+tcq={tcq}"], d, ok=False)
    known = "SDF INFO|:(7|9): Chosen value not defined|negative HOLD limit"          # 第 7、9 行写的是电压和温度；负的保持时间 Icarus 当作 0，只会更严
    lines = [x for x in out.split("\n") if x and "finish called" not in x and not re.search(known, x)]
    lost = [x for x in lines if re.search("SDF (ERROR|WARNING)", x)]
    if lost:
        sys.exit(f"SDF 有 {len(lost)} 行没有用上，延迟就不全：\n" + "\n".join(lost[:4]))
    late = [x for x in lines if (m := re.match(r"Timing violation: .* at ([\d.]+) \(module units\)", x)) and float(m[1]) >= half]       # 第一个时钟沿以前，是电路从 x 里安定下来
    lines = [x for x in lines if not x.startswith("Timing violation")]
    if late:
        lines = [x.replace("PASS", "FAIL") for x in lines] + [f"      存储单元报了 {len(late)} 次建立、保持或脉冲宽度不够，第一次：" + re.sub(r", cells.v:\d+", "", late[0])]
    return "\n".join(lines)


def delays(folder: Path, corner: str, ideal: bool = False) -> Path:
    """一定要写 set_propagated_clock：自己的单元，写脉冲 W 在工具眼里是时钟脚。时钟当成理想的，W 的边沿就算作无限陡，
    W → 读口那一段在 SDF 里少 0.11 ns，仿真比静态时序乐观。period 那一项检查就是为了抓这种事。"""
    out = folder / f"{corner}.sdf"
    (folder / f"sdf_{corner}.tcl").write_text(f"read_liberty {C.LIB[corner]}\nread_verilog out.v\nlink_design rf_hand\n{'read_spef net.spef' if (folder / 'net.spef').exists() else ''}\ncreate_clock -name c -period 4 [get_ports clk]\n{'' if ideal else 'set_propagated_clock [get_clocks c]'}\nset_input_transition 0.1 [all_inputs]\n"
                                              f"set_load 0.005 [all_outputs]\nwrite_sdf -include_typ -no_timestamp -no_version {out.name}\nexit\n", encoding="utf-8")
    log = sh([J.STA if J.STA.exists() else J.VENV_STA, "-no_splash", "-exit", f"sdf_{corner}.tcl"], folder)
    if not out.exists():
        sys.exit("OpenSTA 没有写出 SDF：\n" + log[-600:])
    shared(out)
    return out


def shared(f: Path) -> int:
    """位线这样有几个驱动的线，Icarus 不认它的 INTERCONNECT（Could not find intermodpath），线上的延迟就悄悄丢了。
    每个驱动只有一个负载，所以把这段线的延迟加进驱动它的那个单元自己的延迟里，总数一点不变。→ 搬了几段"""
    text = f.read_text(encoding="utf-8")
    wire = re.compile(r"^ *\(INTERCONNECT (\S+) (\S+) \(([\d.]*):[\d.]*:([\d.]*)\)(?: \(([\d.]*):[\d.]*:([\d.]*)\))?\)\n", re.M)
    drivers: dict = {}
    for m in wire.finditer(text):
        drivers.setdefault(m[2], set()).add(m[1])
    many = {a for s in drivers.values() if len(s) > 1 for a in s}
    move: dict = {}
    for m in wire.finditer(text):
        if m[1] in many:
            t = (float(m[4] or 0), float(m[6] or m[4] or 0))
            if move.setdefault(m[1], t) != t:
                sys.exit(f"{m[1]} 推着几个负载，线的延迟各不相同，不能并进单元里")
    text = wire.sub(lambda m: "" if m[1] in many else m[0], text)

    def block(m: re.Match) -> str:
        inst = (re.search(r"\(INSTANCE (\S+)\)", m[0]) or [0, ""])[1]

        def arc(a: re.Match) -> str:
            t = move.get(f"{inst}/{a[2]}")
            if not t:
                return a[0]
            v = [float(x or 0) + t[k] for k, x in enumerate((a[3], a[4]))]
            return a[1] + " ".join(f"({x:.3f}:{x:.3f}:{x:.3f})" for x in v)
        return re.sub(r"(\(IOPATH (?:\([^)]*\)|\S+) (\S+) )\([\d.]*:[\d.]*:([\d.]*)\) \([\d.]*:[\d.]*:([\d.]*)\)", arc, m[0])
    f.write_text(re.sub(r"^ \(CELL\n.*?^ \)\n", block, text, flags=re.M | re.S), encoding="utf-8")
    return len(move)


def ports(f: Path) -> int:
    """输入端口是一根向量、它的一位又接着好几个单元时，Icarus 只收下第一段线的延迟，其余的报 Could not find intermodpath。
    每只输入脚只有一个来源，所以把这段线的延迟加进那个单元从这只脚出发的延迟里，每条路的总数不变。→ 搬了几段"""
    text = f.read_text(encoding="utf-8")
    wire = re.compile(r"^ *\(INTERCONNECT ([^\s/]+) (\S+)/(\S+) \([\d.]*:[\d.]*:([\d.]*)\)(?: \([\d.]*:[\d.]*:([\d.]*)\))?\)\n", re.M)
    count: dict = {}
    for m in wire.finditer(text):
        count[m[1]] = count.get(m[1], 0) + 1
    move = {(m[2], m[3]): max(float(m[4] or 0), float(m[5] or 0)) for m in wire.finditer(text) if count[m[1]] > 1}
    text = wire.sub(lambda m: "" if count[m[1]] > 1 else m[0], text)

    def block(m: re.Match) -> str:
        inst = (re.search(r"\(INSTANCE (\S+)\)", m[0]) or [0, ""])[1]

        def arc(a: re.Match) -> str:
            t = move.get((inst, a[2]))
            if not t:
                return a[0]
            return a[1] + " ".join(f"({x:.3f}:{x:.3f}:{x:.3f})" for x in (float(a[3] or 0) + t, float(a[4] or 0) + t))
        return re.sub(r"(\(IOPATH (?:\((?:posedge|negedge) )?(\w+)\)? \S+ )\([\d.]*:[\d.]*:([\d.]*)\) \([\d.]*:[\d.]*:([\d.]*)\)", arc, m[0])
    f.write_text(re.sub(r"^ \(CELL\n.*?^ \)\n", block, text, flags=re.M | re.S), encoding="utf-8")
    return len(move)


def period(name: str, corners: list[str], cycles: int, ideal: bool = False) -> int:
    import rf_array
    y, folder, bad = rf_array.yardstick(), pnr.OUT / name, 0
    print("最短周期，ns。最慢的路只有半个周期，仿真取数又不留建立时间，所以仿真应当正好短两个建立时间\n角       静态时序      仿真里还对的")
    for c in corners:
        sdf, sta = delays(folder, c, ideal), y.measure(name, c)
        lo, hi = 0.3 * sta["period"], 1.3 * sta["period"]
        good = lambda p: "PASS" in simulate(folder / "out.v", f"{name}_{c}_p", sdf, cycles, p / 2, y.TCQ[c], c)
        if not good(hi):
            print(f"{c}   FAIL  周期 {hi:.2f} ns 也读错")
            bad += 1
            continue
        while hi - lo > 0.02:
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if good(mid) else (mid, hi)
        gap = sta["period"] - 2 * y.TSU[c] - hi
        ok = abs(gap) <= 0.03 * sta["period"]
        bad += not ok
        print(f"{c}{sta['period']:>14.2f}{hi:>16.2f}      静态 − 2 × {y.TSU[c]} − 仿真 = {gap:+.2f} ns  {'PASS' if ok else 'FAIL'}", flush=True)
    if ideal:
        print("写 SDF 的时候故意漏了 set_propagated_clock：" + ("PASS  检查响了" if bad else "FAIL  检查没有响"))
        return not bad
    return bool(bad)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["formal", "sim", "period"])
    ap.add_argument("layout", nargs="?")
    ap.add_argument("--bug", choices=sorted(BUGS))
    ap.add_argument("--cycles", type=int, default=20000)
    ap.add_argument("--lib", action="store_true", help="对手那一份：每一位用库里的单元")
    ap.add_argument("--park", action="store_true", help="没有问到的 bank 停在第 0 个字上的那一版")
    ap.add_argument("--move", action="store_true", help="formal：clk 是低的时候输入也会动")
    ap.add_argument("--half", type=float, default=2.0)
    ap.add_argument("--ideal", action="store_true", help="period：写 SDF 时故意漏掉 set_propagated_clock，看检查会不会响")
    ap.add_argument("--corners", default="tt ss ff")
    a = ap.parse_args()
    if a.what == "period":
        return 2 * period(a.layout, a.corners.split(), a.cycles, a.ideal)
    if a.layout:
        folder, bad = pnr.OUT / a.layout, 0
        for corner in a.corners.split():
            half = a.half * {"tt": 1, "ss": 2, "ff": 0.7}[corner]
            out = simulate(folder / "out.v", f"{a.layout}_{corner}", delays(folder, corner), a.cycles, half, 0.35 * half / a.half, corner)
            bad += "PASS" not in out
            print(f"{corner}，周期 {2 * half:.1f} ns：{out}")
        return bool(bad)
    m, _ = rf_own.build("lib" if a.lib else "own", park="1" if a.park or a.bug == "bank" else "")
    if a.bug:
        break_it(m, a.bug)
        print(f"故意弄坏：{BUGS[a.bug]}")
    if a.what == "formal":
        ok, say = formal(m, a.move)
        print(f"{'PASS' if ok else 'FAIL'}  {say}")
        return not ok
    d = B / "net"
    out = simulate(C.write(m, d / f"net{a.bug or ''}.v"), a.bug or "gate", cycles=a.cycles)
    print(out)
    return "PASS" not in out


if __name__ == "__main__":
    sys.exit(main())

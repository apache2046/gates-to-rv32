#!/usr/bin/env python3
"""手工搭的寄存器堆对不对。三样检查，一样比一样贴近芯片：

    python3 rf_check.py pairs            每一对互相咬住的门，接法是不是都一样；数据线和反相数据线是不是真的互为反相
    python3 rf_check.py formal           证明：每个半周期走一步，从任何对得上的状态出发，不管输入是什么，两个半周期以后还对得上，读口也相同
    python3 rf_check.py sim [版图名]      门级网表仿真两万个周期；给了版图名就用布线以后的网表和延迟（tt、ss、ff 三个角）
    python3 rf_check.py rtl              rtl/rf_low.sv 综合出来的网表（aoi、ord 两种）：接法、证明、仿真，三样都做
    python3 rf_check.py rtl 版图名       同样三样，查布线以后写出来的网表：工具一路上换过大小号，插过缓冲器和二极管
    python3 rf_check.py skew 版图名       时钟晚到寄存器堆多少还守得住：静态算一个数，再用仿真从小到大试到出错为止，三个角
    加 --write high 换成 clk 为高时写的那一种；--read、--store 见 rf.py；--bug 名字：故意弄坏，检查必须能发现

formal 里把一对 a21oi 换成一个锁存器：pairs 查接法，bitcell.py 用晶体管级仿真查这样接确实是一个锁存器，三步连起来才完整。
"""
from __future__ import annotations

import argparse
import copy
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
import rf  # noqa: E402
import rf_time  # noqa: E402
import twin  # noqa: E402
from rf_time import FAST  # noqa: E402
from env import tool_env  # noqa: E402
from gds_sim import KNOWN  # noqa: E402  读 SDF 时意料之中的提示

B = HERE / "build" / "check"
RTL = ROOT / "cpu/common/regfile.sv"
one = lambda c, q: c["connections"][q][0]


def sh(cmd: list, cwd: Path = B, ok: bool = True, limit: int = 3600) -> str:
    try:
        r = subprocess.run([str(x) for x in cmd], cwd=cwd, env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=limit)
    except subprocess.TimeoutExpired:
        return f"FAIL  {limit} 秒还没有停：没有延迟的仿真里，两个咬住的门同时放开，会在同一时刻来回翻个不停"
    if ok and r.returncode:
        sys.exit(f"{cmd[0]} 出错：\n" + (r.stdout + r.stderr)[-1500:])
    return r.stdout + r.stderr


# ───────────── 接法 ─────────────
def ours(m: dict) -> dict:
    """从 rtl/rf_low.sv 综合来的网表：存储门改成这里用的名字 n_w、q_w，下面的检查就都能用。"""
    def name(i: str) -> str:
        if a := re.search(r"g_word\[(\d+)\]\.g_aoi\.g_bit\[(\d+)\]\.u_([nq])$", i):
            return f"{a[3]}_w{a[1]}_b{a[2]}"
        a = re.search(r"g_word\[(\d+)\]\.q\[(\d+)\]_reg$|regs\[(\d+)\]\[(\d+)\]_reg$", i)       # 库里的锁存器、触发器
        a = a and [None, a[1] or a[3], a[2] or a[4]]
        return f"q_w{a[1]}_b{a[2]}" if a else i
    return {**m, "top": "rf_hand", "cells": {name(i): c for i, c in m["cells"].items() if "__diode_" not in c["type"]}}


def pairs(m: dict) -> list[str]:
    """返回不对的地方。"""
    bad, drv = [], {one(c, q): (i, c) for i, c in m["cells"].items() for q in C.OUTS[c["type"].split("__")[1]] if q in c["connections"]}

    def source(x) -> tuple:
        """顺着缓冲器、延迟单元、反相器往回找，→（源头，反了奇数次还是偶数次）。综合工具会在中间插缓冲器。"""
        odd = False
        while x in drv and re.fullmatch(r"buf|clkbuf|bufbuf|clkdlybuf\w+|dlygate\w+|dlymetal\w+|inv|clkinv|bufinv|clkinvlp", C.INFO[drv[x][1]["type"]]["base"]):
            odd ^= "inv" in C.INFO[drv[x][1]["type"]]["base"]
            x = one(drv[x][1], "A")
        return x, odd

    def twins(p, q, depth: int = 3) -> bool:
        """两个源头是不是同一回事：同一根线；或者两个一样的门，每只脚又都接着同一回事（工具会把一个推不动的门复制成两个）。"""
        if p == q:
            return True
        if not depth or p not in drv or q not in drv or C.INFO[drv[p][1]["type"]]["base"] != C.INFO[drv[q][1]["type"]]["base"]:
            return False
        a, b = drv[p][1]["connections"], drv[q][1]["connections"]
        return a.keys() == b.keys() and all(equal(a[k][0], b[k][0], depth - 1) for k in a if a[k][0] != p)

    def equal(a, b, depth: int = 3) -> bool:
        (p, x), (q, y) = source(a), source(b)
        return x == y and twins(p, q, depth)

    def inverse(a, b) -> bool:
        """a、b 是不是反相的一对：源头相同、一根比另一根多反一次，或者来自一对互相咬住的主锁存门。"""
        (p, x), (q, y) = source(a), source(b)
        if twins(p, q):
            return x != y
        (_, p), (_, q) = drv[a], drv[b]
        if C.INFO[p["type"]]["base"] == C.INFO[q["type"]]["base"] == "inv":
            (_, r), (_, s) = drv.get(one(p, "A"), (0, None)), drv.get(one(q, "A"), (0, None))
            if r and s and C.INFO[r["type"]]["base"] == C.INFO[s["type"]]["base"] == "o21ai":
                return one(r, "B1") == one(s, "Y") and one(s, "B1") == one(r, "Y") and one(r, "A1") == one(s, "A1") and inverse_in(one(r, "A2"), one(s, "A2"))
        return False

    def inverse_in(a, b) -> bool:
        return any(x in drv and C.INFO[drv[x][1]["type"]]["base"] == "inv" and one(drv[x][1], "A") == y for x, y in ((a, b), (b, a)))

    n = 0
    for w in range(1, rf.W):
        for b in range(rf.B):
            p, q = m["cells"].get(f"n_w{w}_b{b}"), m["cells"].get(f"q_w{w}_b{b}")
            if not p:
                continue
            n += 1
            ok = one(p, "B1") == one(q, "Y") and one(q, "B1") == one(p, "Y") and equal(one(p, "A2"), one(q, "A2")) and inverse(one(p, "A1"), one(q, "A1"))
            if not ok:
                bad.append(f"x{w} 的第 {b} 位")
    if n not in (0, (rf.W - 1) * rf.B):
        bad.append(f"只有 {n} 对")
    return bad


def as_latch(m: dict) -> dict:
    """证明用的一份：每一对换成一个锁存器单元加一个反相器。"""
    m = {**m, "cells": dict(m["cells"])}
    for kind, a, b, latch, gate in (("n_w", "n_", "q_", "dlxtp_1", "GATE"), ("ma_b", "ma_", "mb_", "dlxtn_1", "GATE_N")):
        for i in [x for x in m["cells"] if x.startswith(kind)]:
            p, q = m["cells"].pop(i), m["cells"].pop(b + i[len(a):])
            if kind == "n_w":                                        # q 存 d，n 是 q 的反
                d, g, x, xn = one(p, "A1"), one(p, "A2"), one(q, "Y"), one(p, "Y")
            else:                                                    # 主锁存器：mb 的输出等于写数据，ma 的是它的反
                d, g, x, xn = one(p, "A2"), one(p, "A1"), one(q, "Y"), one(p, "Y")
            m["cells"][b + i[len(a):]] = {"type": f"sky130_fd_sc_hd__{latch}", "connections": {"D": [d], gate: [g], "Q": [x]}}
            m["cells"]["inv_" + i] = {"type": "sky130_fd_sc_hd__inv_1", "connections": {"A": [x], "Y": [xn]}}
    return m


# ───────────── 证明 ─────────────
FORMAL = '''// 每走一步是半个周期。输入只在上升沿以后变一次，整个周期不动。
module fv_rf (input logic we_in, input logic [4:0] wa_in, ra1_in, ra2_in, input logic [31:0] wd_in);
    logic clk = 1'b1;
    logic we; logic [4:0] wa, ra1, ra2; logic [31:0] wd, a1, a2, b1, b2;
    logic [31:0][31:0] gold;                                    // RTL 的 32 个寄存器
    logic [1023:0] hand;                                        // 网表里的存储点，每 32 位一个字
    always_ff @($global_clock) begin
        clk <= !clk;
        if (!clk) begin we <= we_in; wa <= wa_in; ra1 <= ra1_in; ra2 <= ra2_in; wd <= wd_in; end
    end
    regfile #(.BYPASS (BYP)) u_rtl (.clk (clk), .we (we), .waddr (wa), .wdata (wd), .raddr1 (ra1), .rdata1 (a1), .raddr2 (ra2), .rdata2 (a2), .st (gold));
    rf_hand u_net (.clk (clk), .we (we), .waddr (wa), .wdata (wd), .raddr1 (ra1), .rdata1 (b1), .raddr2 (ra2), .rdata2 (b2), .state (hand));
    logic once = 1'b0;                                          // 第一步只作假设：两边从相同的值开始
    always_ff @($global_clock) once <= 1'b1;
    always_comb if (once && !clk) assert (a1 == b1 && a2 == b2);          // 周期的后半段，读口相同
    for (genvar i = 1; i < 32; i++) begin : g                             // 存的值也相同。clk 为低时写的那一种，锁存器比 RTL 早半个周期拿到新值
        always_comb if (once) assert (hand[32 * i +: 32] == ((BYP && !clk && we && wa == i) ? wd : gold[i]));
                    else      assume (hand[32 * i +: 32] == gold[i]);
    end
endmodule
'''


def formal(m: dict, write: str) -> tuple[bool, str]:
    d = B / f"formal_{write}_{len(m['cells'])}"
    d.mkdir(parents=True, exist_ok=True)
    m = as_latch(copy.deepcopy(m))
    out = lambda i: one(m["cells"][i], "Q")

    inv = rf_inverted(m)
    bits, extra = ["0"] * 32, {}
    for w in range(1, rf.W):
        for b in range(rf.B):
            x = out(f"q_w{w}_b{b}")
            if inv:                                                  # 存的是反相的数，接出来以前再反一次
                y = 10 ** 6 + w * 32 + b
                extra[f"st_{w}_{b}"] = {"type": "sky130_fd_sc_hd__inv_1", "connections": {"A": [x], "Y": [y]}}
                x = y
            bits.append(x)
    m["cells"].update(extra)
    m["ports"] = {**m["ports"], "state": {"direction": "output", "bits": bits}}
    m["netnames"] = {k: {"bits": p["bits"], "hide_name": 0} for k, p in m["ports"].items()}
    C.write(m, d / "net.v")
    cellsim.write(d / "net.v", d / "cells.v")
    text = (d / "cells.v").read_text(encoding="utf-8")
    (d / "cells.v").write_text(re.sub(r"specify.*?endspecify", "", re.sub(r"initial \w+ = 1'b0;", "", text), flags=re.S), encoding="utf-8")
    rtl = RTL.read_text(encoding="utf-8")                            # 同一份 RTL，只多接出一个口：32 个寄存器的值
    a = rtl.replace("    output logic [31:0] rdata2\n);", "    output logic [31:0] rdata2,\n    output logic [31:0][31:0] st\n);")
    k = a.rindex("endmodule")
    assert a != rtl
    (d / "regfile.sv").write_text(a[:k] + "    for (genvar i = 0; i < 32; i++) begin : g_st assign st[i] = regs[i]; end\n" + a[k:], encoding="utf-8")
    text = FORMAL.replace("BYP)", f"1'b{int(write != 'high')})").replace("(BYP &&", f"(1'b{int(write == 'low')} &&")      # ff：触发器版，读口有旁路，存的值上升沿才变
    (d / "fv.sv").write_text(text, encoding="utf-8")
    (d / "rf.sby").write_text('''[options]
mode prove
depth 4
multiclock on
[engines]
smtbmc bitwuzla
[script]
read_verilog -formal -sv cells.v net.v regfile.sv fv.sv
prep -top fv_rf
memory_map
opt -fast
[files]
cells.v
net.v
regfile.sv
fv.sv
''', encoding="utf-8")
    log = sh(["sby", "-f", "rf.sby"], cwd=d, ok=False)
    if "DONE (PASS" in log:
        return True, "归纳法成立：从任何一个对得上的状态出发，读口和 992 位存储一直对得上"
    bad = re.search(r"[Aa]ssert failed in \S+: (\S+)", log)
    return False, f"找到反例，{bad[1] if bad else log.strip()[-300:]}（波形在 {d.relative_to(ROOT)}/rf/）"


def rf_inverted(m: dict) -> bool:
    """dlx 配 oai、tri 读法时，锁存器里存的是反相的数。看它的 D 接的是哪一组驱动。"""
    c = m["cells"]["q_w1_b0"]
    return C.INFO[c["type"]]["kind"] == "latch" and "dn_b0" in m["cells"] and one(c, "D") == one(m["cells"]["dn_b0"], "Y")


# ───────────── 仿真 ─────────────
def probe(m: dict) -> str:
    """测试台要看每一位存的值：把网表里每个存储门的输出接到 state[字][位]。"""
    out, inv = ["assign state[0] = 32'd0;"], "~" if rf_inverted(m) else ""
    for w in range(1, rf.W):
        pin = lambda b: "Y" if C.INFO[m["cells"][f"q_w{w}_b{b}"]["type"]]["base"] == "a21oi" else "Q"
        out.append(f"assign state[{w}] = {{" + ", ".join(f"{inv}dut.q_w{w}_b{b}.{pin(b)}" for b in reversed(range(rf.B))) + "};")
    return "\n".join(out) + "\n"


def simulate(m: dict, write: str, net: Path | None = None, sdf: Path | None = None, cycles: int = 20000, half: float = 2.0, tcq: float = 0.35, tag: str = "gate", vcd: Path | None = None, limit: int = 3600, skew: float = 0.0, alate: float = 0.0) -> str:
    d = B / f"sim_{tag}_{write}"
    d.mkdir(parents=True, exist_ok=True)
    if not net:
        net = C.write(m, d / "net.v")
    (d / "state.svh").write_text(probe(m), encoding="utf-8")
    cellsim.write(net, d / "cells.v")
    text = (d / "cells.v").read_text(encoding="utf-8")              # 单元库里三态门的功能写在另一处，公共的模型程序不认识，这里补上
    (d / "cells.v").write_text(re.sub(r"module sky130_fd_sc_hd__einvp_1\b.*?endmodule", "module sky130_fd_sc_hd__einvp_1 (input A, TE, output Z);\n    assign Z = TE ? !A : 1'bz;\nendmodule", text, flags=re.S), encoding="utf-8")
    defs = [f"-DDUT={m['top']}", f"-DBYP=1'b{int(write == 'low')}", f'-DSTATE="{d / "state.svh"}"'] + ([f'-DSDF="{sdf}"'] if sdf else []) + ([f'-DVCD="{vcd}"'] if vcd else [])
    sh(["iverilog", "-g2012", *(["-gspecify", "-ginterconnect", "-Ttyp"] if sdf else ["-gno-specify"]), *defs, f"-Ptb_rf.CYCLES={cycles}", "-s", "tb_rf", "-o", "tb.vvp", "cells.v", net, RTL, HERE / "tb/tb_rf.sv"], cwd=d)
    out = sh(["vvp", "-n", "tb.vvp", f"+half={half}", f"+tcq={tcq}", f"+skew={skew}", f"+alate={alate}", *(["+vcd"] if vcd else [])], cwd=d, ok=False, limit=limit)
    return "\n".join(x for x in out.split("\n") if x and "finish called" not in x and not any(re.search(p, x) for p, _ in KNOWN))


def delays(folder: Path, top: str, corner: str) -> Path:
    """布线以后的网表加寄生参数 → SDF。互相咬住的一对门是一个环，见 twin.py：写两次，先把 q 换成替身，再把 n 换成替身，每个单元取它自己没有被换掉的那一次。"""
    out, text = folder / f"{corner}.sdf", []
    name = lambda b: m[1].replace("\\", "") if (m := re.search(r"\(INSTANCE (\S+)\)", b)) else ""
    net = (folder / "out.v").read_text(encoding="utf-8")
    for k, pick in enumerate((twin.Q, twin.N)):
        f, v = folder / f"{corner}_{k}.sdf", folder / f"cut_{corner}_{k}.v"
        f.unlink(missing_ok=True)
        v.write_text(twin.net(net, pick), encoding="utf-8")
        (folder / f"sdf_{corner}.tcl").write_text(f"read_liberty {C.LIB[corner]}\nread_liberty {twin.lib(corner)}\nread_verilog {v.name}\nlink_design {top}\nread_spef net.spef\ncreate_clock -name c -period 4 [get_ports clk]\n"
                                                  f"set_input_transition 0.1 [all_inputs]\nset_load 0.005 [all_outputs]\nwrite_sdf -include_typ -no_timestamp -no_version {f.name}\nexit\n", encoding="utf-8")
        log = sh([J.STA if J.STA.exists() else J.VENV_STA, "-no_splash", "-exit", f"sdf_{corner}.tcl"], cwd=folder)
        if not f.exists():
            sys.exit("OpenSTA 没有写出 SDF：\n" + log[-600:])
        text.append(re.split(r"(?m)^(?= \(CELL$)", f.read_text(encoding="utf-8")))
        f.unlink()
        v.unlink()
    other = {name(b): b for b in text[1]}
    done = "".join(other[name(b)] if twin.Q(name(b)) else b for b in text[0])
    if "_cut" in done or re.search(r"IOPATH B1 Y \(0\.000:0\.000:0\.000\)", done):
        sys.exit("SDF 里还有没算出来的反馈脚")
    out.write_text(done, encoding="utf-8")
    return out


# ───────────── 故意弄坏 ─────────────
BUGS = {"swap": "两位的数据线接反", "loop": "一位的反馈线接到隔壁", "select": "两个字的选择线互换", "strobe": "写脉冲绕过时钟"}


def break_it(m: dict, bug: str) -> None:
    c = m["cells"]
    if bug == "swap":
        c["q_w9_b3"]["connections"]["A1"], c["q_w9_b4"]["connections"]["A1"] = c["q_w9_b4"]["connections"]["A1"], c["q_w9_b3"]["connections"]["A1"]
    elif bug == "loop":
        c["n_w9_b3"]["connections"]["B1"] = list(c["q_w9_b4"]["connections"]["Y"])
    elif bug == "select":
        a, b = c["r1_b7_p0_k3"]["connections"], c["r1_b7_p0_k4"]["connections"]
        a["A1"], b["A1"] = b["A1"], a["A1"]
    elif bug == "strobe":                                            # 一组四个字的写脉冲不再看时钟
        c["grp_k2"]["connections"]["A"] = ["0"]


def how_late(m: dict, a: argparse.Namespace, folder: Path) -> int:
    """静态算出来的应当不多于仿真经得起的，反过来就说明哪里算错了。数据先到的那一种，静态要严一些：两根数据线里早到的一根也不许碰到还没关严的脉冲。
    只有一根变了的时候，两个门都被压到 0，脉冲一关，谁先升起来谁赢；仿真里总是原来的值赢，设计不能指望这个。"""
    bad = 0
    for corner in a.corners.split():
        k = {"tt": 1, "ss": 2, "ff": 0.7}[corner]                       # 时钟晚到，后半个周期也跟着变短。这里只看 hold，所以把周期放得很宽
        half, sdf, t = 2 * a.half * k, delays(folder, m["top"], corner), rf_time.measure(a.layout, corner)
        for zh, key, order in (("数据先到", "race_data", 0.4), ("地址先到", "race_addr", -0.3)):
            go = lambda s: "PASS" in simulate(m, a.write, folder / "out.v", sdf, a.cycles, half, FAST[corner], tag=f"{a.layout}_{corner}_skew", skew=round(s, 3), alate=half * order)
            want = t[key]
            lo, hi = max(0.0, want), max(0.0, want) + 1.5 * k
            safe, end = go(lo), not go(hi)
            while safe and end and hi - lo > 0.04 * k:
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if go(mid) else (lo, mid)
            bad += not (safe and end)
            print(f"{'PASS' if safe and end else 'FAIL'}  {corner}，{zh}：静态算，时钟最多晚到 {want:.3f} ns；仿真里" + (f"晚到 {lo:.2f} ns 还对，{hi:.2f} ns 就写坏了" if safe and end else f"晚到 {lo:.2f} ns 已经写坏了" if not safe else f"晚到 {hi:.2f} ns 也没有写坏，这个检查没有用"), flush=True)
    return bool(bad)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["pairs", "formal", "sim", "skew", "rtl"])
    ap.add_argument("layout", nargs="?")
    ap.add_argument("--store", default="aoi")
    ap.add_argument("--read", default="oai")
    ap.add_argument("--write", default="low", choices=["low", "high"])
    ap.add_argument("--bug", choices=sorted(BUGS))
    ap.add_argument("--cycles", type=int, default=20000)
    ap.add_argument("--half", type=float, default=2.5, help="典型工艺角下半个周期多少 ns；ss 加倍，ff 乘 0.7")
    ap.add_argument("--corners", default="tt ss ff")
    ap.add_argument("--skew", type=float, default=0.0, help="时钟晚到多少 ns")
    a = ap.parse_args()
    m, _ = rf.build(a.store, a.read, a.write)
    if a.bug:
        break_it(m, a.bug)
        print(f"故意弄坏：{BUGS[a.bug]}")
    if a.what == "pairs":
        bad = pairs(m)
        print("PASS  992 对，每一对都是同样的接法，两根数据线互为反相" if not bad else f"FAIL  {len(bad)} 处接法不对：{'、'.join(bad[:4])}")
        return bool(bad)
    if a.what == "formal":
        bad = pairs(m)                                               # 证明时一对门只当一个锁存器看，前提是接法都对
        ok, say = (False, f"{len(bad)} 对存储门的接法不对，不用证了：{'、'.join(bad[:4])}") if bad else formal(m, a.write)
        print(f"{'PASS' if ok else 'FAIL'}  {say}")
        return not ok
    if a.what == "rtl":
        import rf_tool
        bad = 0
        import pnr
        for n in [a.layout] if a.layout else ["aoi", "ord"]:
            edge = bool(re.match(r"handplace_rf_(ff|icg)_", n))            # 触发器的两种
            q = ours(C.read(pnr.OUT / n / "out.v", re.search(r"^link_design (\S+)", (pnr.OUT / n / "run.tcl").read_text(encoding="utf-8"), re.M)[1]) if a.layout else rf_tool.netlist(n))
            if a.bug == "swap":
                break_it(q, a.bug)
            odd = pairs(q)
            ok, say = (False, f"{len(odd)} 对存储门的接法不对：{'、'.join(odd[:4])}") if odd else formal(q, "ff" if edge else "low")
            out = "接法不对，不用仿真了" if odd else "PASS  触发器版只做证明" if edge else simulate(q, "low", cycles=a.cycles, tag=f"rtl_{n}")
            bad += not ok or "PASS" not in out
            print(f"{n}，{len(q['cells'])} 个单元\n{'PASS' if ok else 'FAIL'}  {say}\n{out}", flush=True)
        return bool(bad)
    if not a.layout:
        out = simulate(m, a.write, cycles=a.cycles, tag="bug" if a.bug else f"{a.store}_{a.read}", limit=30 if a.bug else 3600)
        print(out)
        return "PASS" not in out
    import pnr
    folder, bad = pnr.OUT / a.layout, 0
    m = {**C.read(folder / "out.v", m["top"]), "top": m["top"]}
    if a.what == "skew":
        return how_late(m, a, folder)
    for corner in a.corners.split():
        half = a.half * {"tt": 1, "ss": 2, "ff": 0.7}[corner]
        out = simulate(m, a.write, folder / "out.v", delays(folder, m["top"], corner), a.cycles, half, FAST[corner], tag=f"{a.layout}_{corner}", skew=a.skew)
        bad += "PASS" not in out
        print(f"{corner}，周期 {2 * half:.1f} ns：{out}")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())

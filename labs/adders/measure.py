"""把加法器放到同一把尺子下面量。每个子命令打印一张表：

    python3 measure.py levels                    照字面翻译成门：八种加法器、四种位宽，几级、几个门
    python3 measure.py one NAME N [文件]         只量一种（make levels-NAME N=32 就是它）
    python3 measure.py opt NAME N [文件]         同上，但先让 Yosys 化简一遍（opt -full），看结构还剩多少
    python3 measure.py limit NAME N 文件 级 门   练习用：级数、门数有没有超过上限
    python3 measure.py sky130                    放进 sky130 标准单元库，按速度优化：延迟和面积
    python3 measure.py nobuf                     同一个库，不许加缓冲、不许换大号单元：谁最怕扇出
    python3 measure.py default                   同一个库，用 Yosys 默认的脚本：结构还在不在
    python3 measure.py ice40                     放进 iCE40 FPGA，布局布线之后的延迟
    python3 measure.py plusmap                   同一个 +，换几种展开方式
    python3 measure.py special                   加一、比大小、三个数相加，各要多少
    python3 measure.py settle                    真的要等多久：数出来的级数，和仿真里量到的
    python3 measure.py chains                    最长的进位接力平均有多长：用 1946 年报告里的递推式算

“照字面翻译”：代码里写了几个门就是几个门，只把常数化简掉，不让综合器重新组织。
"""
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIB = ROOT / ".tools/pdk/sky130_fd_sc_hd/timing/sky130_fd_sc_hd__tt_025C_1v80.lib"
B = Path("build")
B.mkdir(exist_ok=True)

FA, RIP = "fulladd.sv", "fulladd.sv ripple.sv"
SRC = {"ripple": RIP, "cskip": f"{RIP} cskip.sv", "csel": f"{RIP} csel.sv", "cla": "lcu4.sv cla.sv", "sklansky": "sklansky.sv",
       "koggestone": "koggestone.sv", "brentkung": "sol/brentkung.sv", "plus": "plus.sv"}
NEEDS = {"cskip": RIP, "csel": RIP, "ripple": FA, "cla": "lcu4.sv", "cla16": "lcu4.sv", "csel16": RIP}


def sh(cmd):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if r.returncode:
        sys.exit(f"{' '.join(map(str, cmd))[:300]}\n{r.stdout[-1500:]}")
    return r.stdout


def literal(top, n, extra="", simplify=""):
    """照字面翻译成门的 Yosys 命令。+ 不是门，先按 Yosys 自己的办法展开。n = 0 表示这个模块没有参数 N。"""
    par = f"chparam -set N {n} {top}; " if n else ""
    return f"{par}hierarchy -top {top}; proc; flatten; opt_expr; opt_clean; {simplify} alumacc; maccmap; alumacc; {extra} techmap; opt_expr; opt_clean -purge"


def count(src, top, n, how=None):
    out = sh(["yosys", "-p", f"read_verilog -sv {src}; {how or literal(top, n)}; ltp -noff; stat"])
    return int(re.findall(r"length=(\d+)", out)[-1]), int(re.findall(r"^\s*(\d+)\s+cells$", out, re.M)[-1])


def pmap(f, jobs):
    with ThreadPoolExecutor(4) as ex:
        return list(ex.map(f, jobs))


def need_lib():
    if not LIB.exists():
        sys.exit("没有找到 sky130 工艺库。先运行 python3 tools/setup.py --pdk，或者跳过这一步，直接看书上的结果。")


def sky(src, top, n, prep, fast=True, rescue="buffer;upsize;dnsize;"):
    """映射到标准单元，返回 (延迟 ps, 面积 um2)。每个输出带 33 fF，每个输入由一个 buf_2 驱动；连线不算。
    rescue 是映射之后的补救：负载重的地方插缓冲器，把单元换成更大的型号。"""
    con = B / "sky130.constr"
    con.write_text("set_driving_cell sky130_fd_sc_hd__buf_2\nset_load 33.442\n")
    script = f"-script +strash;map;{rescue}stime,-p" if fast else ""
    out = sh(["yosys", "-p", f"read_verilog -sv {src}; {prep}; abc -liberty {LIB} -constr {con} {script}; opt_clean -purge; stat -liberty {LIB}"])
    return float(re.findall(r"Delay\s*=\s*([\d.]+)\s*ps", out)[-1]), float(re.findall(r"Chip area for .*?:\s*([\d.]+)", out)[-1])


def ice(job):
    """两头各加一排触发器，布局布线，由最高频率倒推一趟要多久。几个随机种子取中位数。"""
    top, n = job
    w = B / f"wrap_{top}_{n}.sv"
    w.write_text(f"""module wrap (input logic clk, input logic si, output logic so);
    logic [{2 * n}:0] in;
    logic [{n}:0] y, q;
    always_ff @(posedge clk) in <= {{in[{2 * n - 1}:0], si}};
    {top} #(.N({n})) u (.a(in[{n - 1}:0]), .b(in[{2 * n - 1}:{n}]), .cin(in[{2 * n}]), .sum(y[{n - 1}:0]), .cout(y[{n}]));
    always_ff @(posedge clk) begin q <= y; so <= ^q; end
endmodule
""")
    out = sh(["yosys", "-p", f"read_verilog -sv {SRC[top]}; chparam -set N {n} {top}; synth_ice40 -top {top}; stat"])
    lut = int((re.findall(r"(\d+)\s+SB_LUT4", out) or ["0"])[-1])
    car = int((re.findall(r"(\d+)\s+SB_CARRY", out) or ["0"])[-1])
    js = B / f"wrap_{top}_{n}.json"
    sh(["yosys", "-q", "-p", f"read_verilog -sv {SRC[top]} {w}; synth_ice40 -top wrap -json {js}"])
    ns = []
    for seed in (1, 2, 3):
        o = sh(["nextpnr-ice40", "--hx8k", "--package", "ct256", "--json", str(js), "--pcf-allow-unconstrained", "--seed", str(seed), "--freq", "300", "--timing-allow-fail"])
        ns.append(1000 / float(re.findall(r"Max frequency for clock.*?: ([\d.]+) MHz", o)[-1]))
    return lut, car, sorted(ns)[1]


UNIT = """`timescale 1ns/1ps
module \\$_AND_ (input A, B, output Y);    assign #1 Y = A & B;     endmodule
module \\$_OR_  (input A, B, output Y);    assign #1 Y = A | B;     endmodule
module \\$_XOR_ (input A, B, output Y);    assign #1 Y = A ^ B;     endmodule
module \\$_NOT_ (input A, output Y);       assign #1 Y = ~A;        endmodule
module \\$_MUX_ (input A, B, S, output Y); assign #1 Y = S ? B : A; endmodule
"""


def settle(top, n):
    """翻译成门、每个门 1 ns，仿真里量：最久的一次，随机数平均。"""
    net, lib = B / f"settle_{top}_{n}.v", B / "unit_cells.v"
    lib.write_text(UNIT)
    sh(["yosys", "-q", "-p", f"read_verilog -sv {SRC[top]}; {literal(top, n)}; write_verilog -noexpr -noattr {net}"])
    vvp = B / f"settle_{top}_{n}.vvp"
    sh(["iverilog", "-g2012", f"-DADDER={top}", f"-DW={n}", "-DFIX", "-s", "tb_settle", "-o", str(vvp), str(lib), str(net), "tb_settle.sv"])
    out = sh(["vvp", "-n", str(vvp)])
    return int(re.search(r"最久 (\d+)", out)[1]), float(re.search(r"平均 ([\d.]+)", out)[1]), int(re.search(r"试了 (\d+)", out)[1])


def chains(n):
    """最长的进位接力（从 1 + 1 出发，一路传过若干个“恰好一个 1”）平均多长。Burks、Goldstine、von Neumann 1946，第 5.6 节。"""
    total = 0.0
    for v in range(1, n + 1):
        p = [0.0] * (n + 1)                         # p[m]：m 位的两个数里，出现长度不小于 v 的接力的概率
        for m in range(v, n + 1):
            p[m] = p[m - 1] + (1 - p[m - v]) / 2 ** (v + 1)
        total += p[n]
    return total


def main(argv):
    what = argv[0] if argv else ""
    if what in ("one", "opt"):
        top, n = argv[1], int(argv[2])
        file = argv[3] if len(argv) > 3 else SRC.get(top, f"{top}.sv").split()[-1]
        if not re.search(r"parameter +int +N\b", Path(file).read_text(encoding="utf-8")):
            n = 0                                       # 这个模块的宽度是写死的
        how = literal(top, n, simplify="opt -full;" if what == "opt" else "")
        d, c = count(f"{NEEDS.get(top, '')} {file}", top, n, how)
        print(f"{top}：{'Yosys 化简之后' if what == 'opt' else '照字面翻译'}，最多穿过 {d} 级门，一共 {c} 个门")
    elif what == "limit":                           # 练习用：不许有 +，级数和门数都不许超
        top, n, file, dmax, cmax = argv[1], int(argv[2]), argv[3], int(argv[4]), int(argv[5])
        src = f"{NEEDS.get(top, '')} {file}"
        ops = sh(["yosys", "-p", f"read_verilog -sv {src}; hierarchy -top {top}; proc; flatten; stat"])
        if re.search(r"\$(add|sub|alu|lcu|macc)\b", ops):
            sys.exit(f"FAIL  {top}：代码里用了 + 或者 -")
        d, c = count(src, top, n)
        ok = d <= dmax and c <= cmax
        print(f"{'PASS' if ok else 'FAIL'}  {top}：最多穿过 {d} 级门（上限 {dmax}），一共 {c} 个门（上限 {cmax}）")
        return 0 if ok else 1
    elif what == "levels":
        jobs = [(t, n) for n in (8, 16, 32, 64) for t in SRC]
        for (t, n), (d, c) in zip(jobs, pmap(lambda j: count(SRC[j[0]], *j), jobs)):
            print(f"  N={n:<3} {t:<11} 级 {d:>4}   门 {c:>5}")
    elif what == "sky130":
        need_lib()
        jobs = [(t, n) for n in (8, 16, 32, 64) for t in SRC]
        for (t, n), (d, a) in zip(jobs, pmap(lambda j: sky(SRC[j[0]], *j, literal(*j)), jobs)):
            print(f"  N={n:<3} {t:<11} 延迟 {d / 1000:>5.2f} ns   面积 {a:>5.0f} um2")
    elif what == "nobuf":
        need_lib()
        names = ("cla", "sklansky", "koggestone", "brentkung")
        jobs = [(t, r) for t in names for r in ("buffer;upsize;dnsize;", "")]
        d = [x[0] / 1000 for x in pmap(lambda j: sky(SRC[j[0]], j[0], 64, literal(j[0], 64), rescue=j[1]), jobs)]
        print("  64 位         补救之后   没有补救")
        for k, t in enumerate(names):
            print(f"  {t:<11}  {d[2 * k]:>5.2f} ns    {d[2 * k + 1]:>5.2f} ns")
    elif what == "default":
        need_lib()
        for t, (d, a) in zip(SRC, pmap(lambda t: sky(SRC[t], t, 32, f"chparam -set N 32 {t}; synth -top {t} -flatten", fast=False), list(SRC))):
            print(f"  N=32  {t:<11} 延迟 {d / 1000:>5.2f} ns   面积 {a:>5.0f} um2")
    elif what == "ice40":
        jobs = [(t, n) for n in (32, 64) for t in SRC]
        for (t, n), (lut, car, ns) in zip(jobs, pmap(ice, jobs)):
            print(f"  N={n:<3} {t:<11} LUT {lut:>4}   进位单元 {car:>3}   延迟 {ns:>5.1f} ns")
    elif what == "plusmap":
        need_lib()
        for name in ("默认", "sklansky", "kogge-stone", "han-carlson"):         # Yosys 自带的几份展开办法，在它的 choices/ 目录里
            prep = literal("plus", 32, "" if name == "默认" else f"techmap -map +/techmap.v -map +/choices/{name}.v;")
            d, c = count("plus.sv", "plus", 32, prep)
            t, a = sky("plus.sv", "plus", 32, prep)
            print(f"  {name:<12} 级 {d:>3}   门 {c:>4}   延迟 {t / 1000:>5.2f} ns   面积 {a:>5.0f} um2")
    elif what == "special":
        forms = (("a + b", 32, "assign y = a + b;"), ("a + 1", 32, "assign y = a + 32'd1;"), ("a < b", 1, "assign y = a < b;"), ("a == b", 1, "assign y = a == b;"),
                 ("a + b + c", 34, "assign y = {2'b0, a} + {2'b0, b} + {2'b0, c};"),
                 ("(a + b) + c", 34, "(* keep *) logic [33:0] t; assign t = {2'b0, a} + {2'b0, b}; assign y = t + {2'b0, c};"))
        for k, (name, w, body) in enumerate(forms):
            f = B / f"special{k}.sv"
            f.write_text(f"module special (input logic [31:0] a, b, c, output logic [{w - 1}:0] y);\n    {body}\nendmodule\n")
            d, n = count(f, "special", 0)
            print(f"  {name:<12} 级 {d:>3}   门 {n:>4}")
    elif what == "settle":
        for t in ("ripple", "cskip", "csel", "koggestone"):
            d, _ = count(SRC[t], t, 32)
            worst, mean, tried = settle(t, 32)
            print(f"  N=32 {t:<11} 数出来 {d:>3} 级   仿真里最久 {worst:>3} 级   随机数平均 {mean:>5.1f} 级   （试了 {tried} 组）")
    elif what == "chains":
        for n in (8, 16, 32, 40, 64):
            print(f"  {n:>2} 位：平均 {chains(n):.2f} 位")
    else:
        sys.exit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

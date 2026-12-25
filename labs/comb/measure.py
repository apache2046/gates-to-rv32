"""同一个功能的几种写法，各综合一遍，把门数、级数、查找表数排成一张表。

    python3 measure.py mux4        四选一的四种写法
    python3 measure.py muxn        N 选一：if 链、case、下标，N = 4 到 32
    python3 measure.py ohmux       独热选择器的三种写法
    python3 measure.py bcdinc      default 给 0 和给 x 的差别
    python3 measure.py popcount    数 1 的两种写法：照原样综合，和让 Yosys 自己整理加法

“门”是 Yosys 通用库里的一个单元；“级”是从任意输入到任意输出最多要穿过几个门；
“LUT”是放进 iCE40 FPGA 时用掉几个 4 输入查找表。
"""
import re
import subprocess
import sys
from pathlib import Path

B = Path("build")
B.mkdir(exist_ok=True)


def yosys(src, top, how):
    r = subprocess.run(["yosys", "-p", f"read_verilog -sv {src}; {how} -top {top}; ltp -noff; stat"],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if r.returncode:
        sys.exit(r.stdout[-1500:])
    depth = re.findall(r"length=(\d+)", r.stdout)[-1]
    cells = re.findall(r"^\s*(\d+)\s+cells$", r.stdout, re.M)[-1]
    lut = re.findall(r"^\s*(\d+)\s+SB_LUT4\s*$", r.stdout, re.M)
    return int(depth), int(cells), int(lut[-1]) if lut else 0


def mux_source(kind, n):
    """写出一个 8 位宽的 N 选一。kind：if、case 或 index。"""
    w = (n - 1).bit_length()
    body = []
    for i in range(n - 1):
        if kind == "if":
            body.append(f"        {'else ' if i else ''}if (sel == {w}'d{i}) y = d[{i}];")
        else:
            body.append(f"            {w}'d{i}: y = d[{i}];")
    if kind == "if":
        body.append(f"        else y = d[{n - 1}];")
    elif kind == "case":
        body = ["        case (sel)"] + body + [f"            default: y = d[{n - 1}];", "        endcase"]
    else:
        body = ["        y = d[sel];"]
    path = B / f"mux{n}_{kind}.sv"
    path.write_text(f"module mux (\n    input  logic [{n - 1}:0][7:0] d,\n    input  logic [{w - 1}:0] sel,\n    output logic [7:0] y\n);\n"
                    "    always_comb begin\n" + "\n".join(body) + "\n    end\nendmodule\n")
    return path


def bcdinc_source(dflt):
    """十进制的一位加一：0 → 1，…，9 → 0。10 到 15 不会出现，default 随便给。"""
    rows = "\n".join(f"            4'd{i}: y = 4'd{(i + 1) % 10};" for i in range(10))
    path = B / f"bcdinc_{'x' if 'x' in dflt else '0'}.sv"
    path.write_text(f"module bcdinc (input logic [3:0] d, output logic [3:0] y);\n    always_comb begin\n        case (d)\n{rows}\n"
                    f"            default: y = {dflt};\n        endcase\n    end\nendmodule\n")
    return path


def row(name, src, top):
    d, c, _ = yosys(src, top, "synth")
    fd, _, lut = yosys(src, top, "synth_ice40")
    print(f"  {name:<14} 门 {c:>4}   级 {d:>3}   LUT {lut:>4}   LUT 级 {fd:>3}", flush=True)


what = sys.argv[1] if len(sys.argv) > 1 else ""
if what == "mux4":
    row("case", "mux4.sv", "mux4")
    row("if", "alt/mux4_if.sv", "mux4")
    row("tree", "alt/mux4_tree.sv", "mux4")
    row("index", "alt/mux4_idx.sv", "mux4")
elif what == "muxn":
    for n in (4, 8, 16, 32):
        for kind in ("if", "case", "index"):
            row(f"N={n} {kind}", mux_source(kind, n), "mux")
elif what == "ohmux":
    row("case", "alt/ohmux_case.sv", "ohmux")
    row("unique-case", "alt/ohmux_uniq.sv", "ohmux")
    row("and-or", "ohmux.sv", "ohmux")
elif what == "bcdinc":
    row("default-0", bcdinc_source("4'd0"), "bcdinc")
    row("default-x", bcdinc_source("'x"), "bcdinc")
elif what == "popcount":
    for name, src in (("chain", "popcount.sv"), ("tree", "alt/popcount_tree.sv")):
        d0, c0, _ = yosys(src, "popcount", "synth -noalumacc")
        d1, c1, _ = yosys(src, "popcount", "synth")
        print(f"  {name:<6} 照原样 门 {c0:>4}   级 {d0:>3}      整理之后 门 {c1:>4}   级 {d1:>3}", flush=True)
else:
    sys.exit(__doc__)

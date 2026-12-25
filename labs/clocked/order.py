"""同样两句赋值的八种写法：用 <= 还是 =，写在一个块里还是两个块里，先写谁。

每一种都配上同一个测试台 tb_shift2.sv，分别交给 Icarus 和 Verilator 仿真，再让 Yosys 综合，
看“第二级比第一级晚一个周期”还成不成立，用了几只触发器。

    make order
"""
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

OUT = Path("build/order")
HEAD = "module shift2 (input logic clk, input logic d, output logic q1, output logic q2);\n"
CASES = [(op, blocks, first) for op in ("<=", "=") for blocks in (1, 2) for first in ("q1", "q2")]


def source(op: str, blocks: int, first: str) -> str:
    """写出一份 shift2：两句赋值按 first 指定的次序排，放进 1 个或 2 个 always_ff。"""
    lines = [f"q1 {op} d;", f"q2 {op} q1;"]
    if first == "q2":
        lines.reverse()
    if blocks == 1:
        body = "    always_ff @(posedge clk) begin\n" + "".join(f"        {t}\n" for t in lines) + "    end\n"
    else:
        body = "".join(f"    always_ff @(posedge clk) {t}\n" for t in lines)
    return HEAD + body + "endmodule\n"


def run(cmd: list[str]) -> tuple[int, str]:
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return p.returncode, p.stdout


def verdict(out: str) -> str:
    """测试台打印了 PASS 就是对；否则取出它在第几纳秒发现不对。"""
    if "PASS  shift2" in out:
        return "对"
    m = re.search(r"FAIL  shift2：(\d+) ns", out)
    if not m:
        sys.exit("没有得到仿真结果：\n" + out)
    return f"错，{m.group(1)} ns"


def pad(s: str, width: int) -> str:
    """按显示宽度补空格，一个汉字占两格。"""
    return s + " " * (width - sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s))


def main() -> None:
    print(pad("写法", 34) + pad("Icarus", 14) + pad("Verilator", 14) + "触发器")
    for op, blocks, first in CASES:
        d = OUT / f"{'nb' if op == '<=' else 'bl'}_{blocks}_{first}"
        d.mkdir(parents=True, exist_ok=True)
        src = d / "shift2.sv"
        src.write_text(source(op, blocks, first), encoding="utf-8")
        run(["iverilog", "-g2012", "-s", "tb_shift2", "-o", f"{d}/sim.vvp", str(src), "tb_shift2.sv"])
        icarus = verdict(run(["vvp", "-n", f"{d}/sim.vvp"])[1])
        rc, log = run(["verilator", "--binary", "--timing", "-Wno-fatal", "-Wno-lint", "--top-module", "tb_shift2",
                       "-Mdir", f"{d}/vl", "-o", "sim", str(src), "tb_shift2.sv"])
        if rc:
            sys.exit("Verilator 没有编译通过：\n" + log)
        veri = verdict(run([f"{d}/vl/sim"])[1])
        _, log = run(["yosys", "-p", f"read_verilog -sv {src}; synth -top shift2 -flatten; stat"])
        ffs = re.findall(r"^\s*(\d+)\s+\$_DFF_P_", log, re.M)[-1]
        what = f"{op:<2}  {'一' if blocks == 1 else '两'}个块，先 {first} 后 {'q2' if first == 'q1' else 'q1'}"
        print(pad(what, 34) + pad(icarus, 14) + pad(veri, 14) + ffs, flush=True)


if __name__ == "__main__":
    main()

"""哪件工具认哪种断言写法。每种写法都配一个犯规的设计和一个守规矩的设计，四条路各真的跑一遍。

    python3 -B support.py
可以用   犯规的报错，守规矩的不报错        不支持   编译就报错
漏掉     编译通过，犯规的却没有报错        误报     守规矩的也报错
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE / "build" / "support"
# 名字，放进模块里的代码。a 只在第 2 个周期为 1；犯规时 b 是 0，寄存器 u 没有初值，第 8 个周期才第一次赋值
CASES = [
    ("立即断言", "always @(posedge clk) if (n == 2) x: assert (b);"),
    ("立即断言带 else", 'always @(posedge clk) if (n == 2) x: assert (b) else $error("b");'),
    ("并发断言，只有条件", "x: assert property (@(posedge clk) !a || b);"),
    ("并发断言，|-> |=> ##n", "x: assert property (@(posedge clk) a |=> b);"),
    ("用 bind 挂检查器", ""),
    ("查 x：$isunknown", "always @(posedge clk) if (n == 2) x: assert (!$isunknown(u));"),
]
BOUND = "module chk (input logic clk, input logic a, input logic b);\n    always @(posedge clk) if (a) x: assert (b);\nendmodule\nbind dut chk c (.clk(clk), .a(a), .b(b));\n"


def source(code: str) -> str:
    return f"""module dut #(parameter bit BAD = 1'b1) (input logic clk);
    logic [3:0] n;
    logic a, b, u;
    initial n = 4'd0;
    if (!BAD) begin : g_known
        initial u = 1'b0;
    end
    always @(posedge clk) if (n != 4'd9) n <= n + 4'd1;
    always @(posedge clk) if (n == 4'd8) u <= 1'b1;
    assign a = (n == 4'd2);
    assign b = !BAD;
    {code}
endmodule
""" + ("" if code else BOUND)


TB = """module tb;
    logic clk = 1'b0;
    dut #(.BAD(1'b1)) guilty (.clk(clk));
    dut #(.BAD(1'b0)) clean  (.clk(clk));
    always #5 clk = ~clk;
    initial #95 $finish;
endmodule
"""


def sh(cmd: list[str], cwd: Path) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def verdict(guilty: bool, clean: bool) -> str:
    return "误报" if clean else "可以用" if guilty else "漏掉"


def icarus(d: Path) -> str:
    if sh(["iverilog", "-g2012", "-s", "tb", "-o", "iv.vvp", "sim.sv"], d)[0]:
        return "不支持"
    out = sh(["vvp", "-n", "iv.vvp"], d)[1]
    return verdict("Scope: tb.guilty" in out, "Scope: tb.clean" in out)


def verilator(d: Path) -> str:
    if sh(["verilator", "-f", str(HERE / "verilator.f"), "--top-module", "tb", "-Mdir", "vl", "sim.sv"], d)[0]:
        return "不支持"
    out = sh(["vl/sim", "+verilator+error+limit+99"], d)[1]
    return verdict("failed in tb.guilty" in out, "failed in tb.clean" in out)


def yosys(read: str):
    def run(d: Path) -> str:
        got = []
        for bad in (1, 0):
            (d / "x.sby").write_text(f"[options]\nmode bmc\ndepth 8\n[engines]\nsmtbmc yices\n[script]\n{read.format(bad=bad)}\nprep -top dut\n[files]\nfv.sv\n")
            out = sh(["sby", "-f", "x.sby"], d)[1]
            if "DONE (ERROR" in out:
                return "不支持"
            got.append("DONE (FAIL" in out)
        return verdict(*got)
    return run


TOOLS = [("Icarus", icarus), ("Verilator", verilator), ("Yosys 自带前端", yosys("read_verilog -formal -sv fv.sv\nchparam -set BAD {bad} dut")),
         ("Yosys 的 slang 前端", yosys("read_slang -D FORMAL --no-synthesis-define -G BAD={bad} --top dut fv.sv"))]


def pad(s: str, n: int) -> str:
    return s + " " * max(0, n - sum(2 if ord(c) > 0x2E7F else 1 for c in s))


def main() -> int:
    print(pad("", 26) + "".join(pad(name, 18) for name, _ in TOOLS).rstrip())
    for k, (name, code) in enumerate(CASES):
        d = WORK / str(k)
        d.mkdir(parents=True, exist_ok=True)
        (d / "fv.sv").write_text(source(code))
        (d / "sim.sv").write_text("`timescale 1ns/1ns\n" + source(code) + TB)
        print(pad(name, 26) + "".join(pad(run(d), 18) for _, run in TOOLS).rstrip(), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

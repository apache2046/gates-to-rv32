"""练习 tristate 的裁判：真值表和一段波形，都拿 Icarus 的 wire 当标准答案。

    python3 -B judge_tristate.py ex/tristate.py
"""
import importlib.util
import itertools
import sys

from compare import check, read_vcd
from lab import icarus, run
from minisim import Sim, X

spec = importlib.util.spec_from_file_location("mine", sys.argv[1])
mine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mine)
VALUES = {"0": 0, "1": 1, "x": X, "z": mine.Z}

# 时刻、驱动者、值：两个器件轮流说话，30 – 40 ns 撞在一起，最后都松手
SCRIPT = [(5, "a", "1"), (10, "a", "z"), (15, "b", "0"), (20, "b", "1"), (30, "a", "0"), (40, "b", "z"), (50, "a", "x"), (55, "a", "z")]

steps = "\n".join(f"        #{t - (SCRIPT[i - 1][0] if i else 0)} {who} = 1'b{v};" for i, (t, who, v) in enumerate(SCRIPT))
open("build/tri.sv", "w").write(f"""module tb_tri;
    logic a = 1'bz, b = 1'bz, c = 1'bz;
    wire  w2, w3;
    assign w2 = a;  assign w2 = b;
    assign w3 = a;  assign w3 = b;  assign w3 = c;
    initial begin
        for (int i = 0; i < 64; i++) begin
            a = pick(i[1:0]); b = pick(i[3:2]); c = pick(i[5:4]);
            #0 $display("%b%b%b %b %b", a, b, c, w2, w3);
        end
    end
    function automatic logic pick(input logic [1:0] k);
        case (k) 0: pick = 1'b0; 1: pick = 1'b1; 2: pick = 1'bx; default: pick = 1'bz; endcase
    endfunction
endmodule
`timescale 1ns/1ns
module tb_bus;
    logic a = 1'bz, b = 1'bz;
    wire  pad;
    assign pad = a;
    assign pad = b;
    initial begin
        $dumpfile("build/tri.vcd");
        $dumpvars(0, tb_bus);
{steps}
        #10 $finish(0);
    end
endmodule
""")

table = {}                                      # 驱动者交来的值 → Icarus 的线上是什么：两个驱动者 16 种，三个 64 种
for line in run(icarus("tb_tri", ["build/tri.sv"], "build/tri.vvp"))[1].splitlines():
    if line.strip():
        ins, w2, w3 = line.split()
        table[ins[:2]], table[ins] = w2, w3
bad = 0
for names, want in table.items():
    got = str(mine.resolve([VALUES[c] for c in names]))
    if got != want:
        bad += 1
        if bad <= 3:
            print(f"  ✗ 驱动者交来 {' '.join(names)}：线上应当是 {want}，你算出 {got}")
print(f"  {'✓' if not bad else '✗'} 真值表：{len(table)} 种组合里错 {bad} 种")

sim = Sim()
pad = mine.Wire(sim, "pad")


@sim.initial
def talk():
    pad.drive("a", mine.Z)
    pad.drive("b", mine.Z)
    for t, who, v in SCRIPT:
        yield t - sim.now
        pad.drive(who, VALUES[v])


sim.run(until=60)
run(icarus("tb_bus", ["build/tri.sv"], "build/bus.vvp"))
bad += check({"pad": pad.wave}, read_vcd("build/tri.vcd"))[0]
if bad:
    print("FAIL  tristate")
    sys.exit(1)
print("PASS  tristate：真值表和波形都和 Icarus 一致")

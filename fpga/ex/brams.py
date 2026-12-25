"""对答案：把每一行说的存储器真的综合一遍（ECP5），数一数用了几块 DP16KD。

    python3 ex/brams.py ex/brams.txt
"""
import re
import subprocess
import sys
from pathlib import Path

# 宽，深，几个读口，有没有字节写使能；次序和 brams.txt 相同
SHAPES = ['32 1024 1 0', '32 1024 2 0', '8 4096 1 0', '64 256 1 0', '16 1100 1 0', '32 16384 1 1']
SRC = """module m #(parameter int W = 32, D = 1024, R = 1, BE = 0, A = $clog2(D)) (input logic clk, input logic [W/8-1:0] we, input logic [A-1:0] wa, input logic [R*A-1:0] ra,
    input logic [W-1:0] wd, output logic [R*W-1:0] rd);
    (* no_rw_check *) logic [W-1:0] mem [D];
    always_ff @(posedge clk) begin
        for (int i = 0; i < W/8; i++) if (we[BE ? i : 0]) mem[wa][8*i +: 8] <= wd[8*i +: 8];
        for (int r = 0; r < R; r++) rd[W*r +: W] <= mem[ra[A*r +: A]];
    end
endmodule
"""


def main() -> int:
    lines = [t for t in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines() if t.strip() and not t.startswith("#")]
    if len(lines) != len(SHAPES):
        print(f"FAIL  应当有 {len(SHAPES)} 行，读到 {len(lines)} 行")
        return 1
    b = Path("build")
    (b / "brams.sv").write_text(SRC, encoding="utf-8")
    wrong = 0
    for line, shape in zip(lines, SHAPES):
        w, d, r, be = map(int, shape.split())
        text, _, mine = line.rpartition("=")
        subprocess.run(["yosys", "-q", "-p", f"read_verilog -sv {b}/brams.sv; chparam -set W {w} -set D {d} -set R {r} -set BE {be} m; synth_ecp5 -top m; tee -q -o {b}/brams.stat stat"], check=True)
        m = re.search(r"(\d+)\s+DP16KD", (b / "brams.stat").read_text(encoding="utf-8"))
        real = int(m[1]) if m else 0
        ok = mine.strip() == str(real)
        wrong += not ok
        print(f"{'对' if ok else '错'}  {text.strip()}：你写的是 {mine.strip()}" + ("" if ok else "，再想想"))
    print(f"FAIL  错了 {wrong} 行" if wrong else "PASS  六行全对")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""一行代码值多少：同一种运算夹在两排触发器中间，放进 iCE40 HX8K 布局布线，量用了多少 LUT、最短能用多长的周期。

    python3 -B price.py            全部，约一两分钟
    python3 -B price.py mul div    只量名字里带这些字的
    python3 -B price.py --json     给生成网页的脚本用

“什么都不做”那一行是触发器到触发器的底价；某种运算的延迟大约是它的周期减去这一行。
布局布线带随机性，换个种子会差百分之几到十几；这里固定用种子 1。
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from env import tool_env  # noqa: E402

OUT = HERE / "build" / "price"
# 名字, 给人看的写法, 表达式（ra、rb、rs 是寄存过的输入，W 位；rs 是 1 位）
OPS = [("none", "什么都不做：y = a", "ra"), ("const_shift", "移固定的位数：a << 3", "ra << 3"), ("and", "按位与：a & b", "ra & rb"),
       ("mux", "二选一：s ? a : b", "rs ? ra : rb"), ("reduce", "全部相或：|a", "W'(|ra)"), ("eq", "相等：a == b", "W'(ra == rb)"),
       ("add", "加：a + b", "ra + rb"), ("ks", "加，手写的前缀树：add_ks", "ks"), ("lt", "小于：a < b", "W'(ra < rb)"), ("shift", "移变量那么多位：a << b", "ra << rb[$clog2(W)-1:0]"),
       ("mul", "乘，取低 W 位：a * b", "ra * rb"), ("div10", "除以常数：a / 10", "ra / W'(10)"), ("div", "除：a / b", "ra / rb")]
TEXT = """module t #(parameter int W = 8) (input logic clk, input logic s, input logic [W-1:0] a, input logic [W-1:0] b, output logic [W-1:0] y);
    logic rs; logic [W-1:0] ra, rb;
    always_ff @(posedge clk) begin rs <= s; ra <= a; rb <= b; y <= @E@; end
endmodule
"""
KS = """module t #(parameter int W = 8) (input logic clk, input logic s, input logic [W-1:0] a, input logic [W-1:0] b, output logic [W-1:0] y);
    logic rs, co; logic [W-1:0] ra, rb, sum;
    add_ks #(.W(W)) u (.a(ra), .b(rb), .cin(1'b0), .s(sum), .cout(co));
    always_ff @(posedge clk) begin rs <= s; ra <= a; rb <= b; y <= sum; end
endmodule
"""


def one(job: tuple[str, str, int]) -> tuple[str, int, dict]:
    name, expr, w = job
    d = OUT / f"{name}{w}"
    d.mkdir(parents=True, exist_ok=True)
    text = KS + (HERE / "rtl" / "add_ks.sv").read_text(encoding="utf-8") if expr == "ks" else TEXT.replace("@E@", expr)
    (d / "t.sv").write_text(text, encoding="utf-8")
    env = tool_env()
    y = subprocess.run(["yosys", "-p", f"read_verilog -sv t.sv; chparam -set W {w} t; synth_ice40 -top t -json t.json; stat"], cwd=d, env=env, capture_output=True, text=True, timeout=600)
    stat = y.stdout[y.stdout.rindex("Printing statistics"):] if "Printing statistics" in y.stdout else ""
    lut = sum(int(n) for n in re.findall(r"^\s+(\d+)\s+SB_LUT4\s*$", stat, re.M))
    p = subprocess.run(["nextpnr-ice40", "--hx8k", "--package", "ct256", "--json", "t.json", "--pcf-allow-unconstrained", "--seed", "1"], cwd=d, env=env, capture_output=True, text=True, timeout=1200)
    freq = re.findall(r"Max frequency for clock\s+'[^']+': ([\d.]+) MHz", p.stderr)
    return name, w, {"lut": lut, "ns": round(1000 / float(freq[-1]), 1) if freq else None}


def main(argv: list[str]) -> int:
    want = [a for a in argv if not a.startswith("--")]
    ops = [o for o in OPS if not want or any(w in o[0] for w in want)]
    with cf.ThreadPoolExecutor(4) as pool:
        got = {(n, w): r for n, w, r in pool.map(one, [(o[0], o[2], w) for o in ops for w in (8, 32)])}
    rows = [{"name": o[0], "text": o[1], "w8": got[(o[0], 8)], "w32": got[(o[0], 32)]} for o in ops]
    if "--json" in argv:
        print(json.dumps(rows, ensure_ascii=False))
        return 0
    print("                              8 位：LUT   周期 ns     32 位：LUT   周期 ns")
    for r in rows:
        pad = 28 - sum(2 if ord(c) > 0x2E7F else 1 for c in r["text"])
        print(f"{r['text']}{' ' * max(1, pad)}{r['w8']['lut']:>8} {r['w8']['ns']:>9}{r['w32']['lut']:>14} {r['w32']['ns']:>9}")
    return 0 if all(r[k]["ns"] for r in rows for k in ("w8", "w32")) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

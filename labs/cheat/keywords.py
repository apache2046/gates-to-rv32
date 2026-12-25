#!/usr/bin/env python3
"""看着像普通名字、其实是保留字：拿它当信号名，四件工具各怎么说。

    python3 -B keywords.py              每个名字一行
    python3 -B keywords.py --json       打印成 JSON，网页用它排版

slang 按标准来，它不认的就是保留字；别的工具有的不会用到那个字，就当普通名字放过去了，换一件工具才出错。
"""
from __future__ import annotations

import json
import sys

from sim import B, pool, sh

NAMES = """before after small medium large weak strong soft global local static dist solve cross cover expect restrict table cell config design library use instance
edge event time priority context export ref type var force release do buf final join bind alias bit byte real signed matches checker program property sequence
let unique within until with new this super null void wait pure rand input_a state count valid""".split()
W = B / "keywords"


def one(name: str) -> dict:
    W.mkdir(exist_ok=True)
    f = W / f"{name}.sv"
    f.write_text(f"module t (input logic clk, input logic [7:0] d, output logic [7:0] q);\n    logic [7:0] {name};\n    always_ff @(posedge clk) {name} <= d;\n    assign q = {name};\nendmodule\n",
                 encoding="utf-8")
    run = {"icarus": ["iverilog", "-g2012", "-t", "null", f], "verilator": ["verilator", "--lint-only", "--top-module", "t", f],
           "yosys": ["yosys", "-q", "-p", f"read_verilog -sv {f}; hierarchy -top t; proc"], "slang": ["slang", "--lint-only", f]}
    return {"name": name, **{k: sh(c)[0] == 0 for k, c in run.items()}}


def main(argv: list[str]) -> int:
    rows = pool(one, NAMES)
    word = {r["name"]: r for r in rows}
    ok = all(all(word[n][k] for k in ("icarus", "verilator", "yosys", "slang")) for n in ("after", "input_a", "state", "count", "valid"))      # 对照：普通名字必须四件都收
    if "--json" in argv:
        print(json.dumps(rows))
        return 0 if ok else 1
    for r in rows:
        print(f"{r['name']:<10}" + "  ".join(f"{k} {'收下' if r[k] else '报错'}" for k in ("icarus", "verilator", "yosys", "slang")))
    print("PASS  对照用的普通名字都收下了" if ok else "FAIL  普通名字也报错，测法有问题")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

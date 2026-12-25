#!/usr/bin/env python3
"""改写过的断言对不对：verif/sva_rewrite.sv 里每种写法，和 labs/sv_features 的参考模型逐段对账。

    python3 -B rewrites.py               2000 段随机波形，每段 16 拍
    python3 -B rewrites.py -n 300        少跑一些
    python3 -B rewrites.py --json        把改写、原来的写法、最小反例打印成 JSON，网页用它排版

参考模型 sva_ref.py 直接按标准的定义写成 Python，和仿真器无关；随机波形也用它那边的。
同一个起点失败一次以后，原来的断言不再报告，拆成几条的写法还会接着报告。所以这里比的是每一段*第一次*报告的周期：
应当报告的都报告了，而且一拍不差；不该报告的一次也没有。
"""
from __future__ import annotations

import json
import re
import sys

from sim import B, HERE, verilator

FEAT = HERE.parent / "sv_features"
sys.path.insert(0, str(FEAT))
from sva_fuzz import FORMS, N, waves  # noqa: E402

SRC = HERE / "verif" / "sva_rewrite.sv"


def load() -> list[dict]:
    text = SRC.read_text(encoding="utf-8")
    model = {name: (form, fn) for name, form, fn in FORMS}
    out = []
    for name, how, body in re.findall(r"^// \[(\w+)\] (.+)\nmodule w_\1 [^\n]*\n    `SVA\n(.*?)^endmodule", text, re.M | re.S):
        lines = "\n".join(t[4:] if t.startswith("    ") else t for t in body.rstrip("\n").split("\n"))
        out.append({"name": name, "how": how, "code": lines, "form": model[name][0]})
    # sva_forms.txt 里写着 WRONG 的，一种都不能少
    said = re.findall(r"^WRONG (\w+)\s+.*\n\s+反例 (.*)$", (FEAT / "sva_forms.txt").read_text(encoding="utf-8"), re.M)
    assert {n for n, _ in said} == {r["name"] for r in out}, sorted({n for n, _ in said} ^ {r["name"] for r in out})
    for r in out:
        r["example"] = dict(said)[r["name"]]
    return out


def main(argv: list[str]) -> int:
    n = int(argv[argv.index("-n") + 1]) if "-n" in argv else 2000
    rs, ws, span = load(), waves(n, 7), N + 1
    rows = ["10000"]                                                            # 每段前面一拍复位；一行是 rst d c b a
    for w in ws:
        rows += ["0" + "".join(s[k] for s in reversed(w)) for k in range(N)] + ["10000"]
    (B / "rewrite.mem").write_text("\n".join(rows) + "\n", encoding="utf-8")
    insts = "\n".join(f"    w_{r['name']} u_{r['name']} (.*);" for r in rs)
    tb = B / "rewrite_tb.sv"
    tb.write_text(f"""`timescale 1ns/1ps
module rw_tb;
    logic       clk = 1'b0, rst, a, b, c, d;
    logic [4:0] mem [{len(rows)}];
    int         k = 0;
    always #5 clk = ~clk;
    initial $readmemb("build/rewrite.mem", mem);
    assign {{rst, d, c, b, a}} = mem[k];
    always @(negedge clk) if (k == {len(rows) - 1}) $finish; else k <= k + 1;
{insts}
endmodule
""", encoding="utf-8")
    rc, out = verilator("rewrite", "rw_tb", ["verif/sva_rewrite.sv", "build/rewrite_tb.sv"], [], ["+verilator+error+limit+100000000"])
    hits: dict[str, list[set[int]]] = {r["name"]: [set() for _ in ws] for r in rs}
    for t, name in re.findall(r"\[(\d+)\] %Error: \S+: Assertion failed in rw_tb\.u_(\w+)", out):
        row = (int(t) - 5000) // 10000 - 1                                      # 第 row 行在 10 row + 5 ns 的上升沿采样，第 0 行是开头的复位
        hits[name][row // span].add(row % span)
    if not any(any(h) for h in hits.values()):
        print(out[-1500:])
        print("FAIL  一次报告也没有，多半是没有编译成功")
        return 1
    model, bad = {name: fn for name, _, fn in FORMS}, 0
    for r in rs:
        wrong = busy = 0
        for w, got in zip(ws, hits[r["name"]]):
            want = model[r["name"]](*[(lambda s: lambda t: 0 <= t < N and s[t] == "1")(s) for s in w])
            busy += bool(want)
            wrong += (min(want) if want else None) != (min(got) if got else None)
        r["ok"], r["busy"], r["wrong"] = wrong == 0 and busy > n // 20, busy, wrong
        bad += not r["ok"]
        if "--json" not in argv and (not r["ok"] or "-v" in argv):
            print(f"{'ok  ' if r['ok'] else 'FAIL'}  {r['name']:<18} {r['form']:<36} {busy} 段里应当有报告，{wrong} 段对不上")
    if "--json" in argv:
        print(json.dumps(rs, ensure_ascii=False))
    else:
        print(f"PASS  {len(rs)} 种改写 × {n} 段随机波形，第一次报告的周期和参考模型全部相同" if not bad else f"FAIL  {bad} 种改写对不上")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

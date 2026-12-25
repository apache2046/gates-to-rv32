#!/usr/bin/env python3
"""断言菜谱的裁判：每条规矩有两种写法（verif/recipes_sva.sv 和 recipes_reg.sv 里同名的模块），逐个周期对账。

    python3 -B recipes.py              好、坏两段波形报得对不对；再用几百段随机波形比两种写法，报告的周期要完全相同
    python3 -B recipes.py --json       把菜谱（规矩、两种写法、两段波形）和结果打印成 JSON，网页用它排版
    python3 -B recipes.py -n 2000      随机波形的段数

两种写法都在 Verilator 里跑；寄存器写法再到 Icarus 里跑一遍，并让 Yosys 读一遍（形式验证要用）。
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

from sim import B, HERE, SORRY, icarus, sh, verilator

SVA, REG = HERE / "verif" / "recipes_sva.sv", HERE / "verif" / "recipes_reg.sv"
GAP, LEN = 2, 10                                    # 每段波形：先复位 2 个周期，再走 10 个周期
W = B / "recipes"


def load() -> list[dict]:
    """从源文件的注释里读出规矩和波形，从模块里取出两种写法的正文。"""
    out, group = [], ""
    sva, reg = SVA.read_text(encoding="utf-8"), REG.read_text(encoding="utf-8")
    for m in re.finditer(r"^// ══ ([^\n]+?) ══$|^// \[(\w+)\] ([^\n]+)\n//   好 ([^\n]+)\n//   坏 ([^\n]+) @(\d+)\nmodule s_\2 \(([^)]*)\);\n    `SVA\n(.*?)^endmodule", sva, re.M | re.S):
        if m[1]:
            group = m[1]
            continue
        name = m[2]
        widths = {}
        for part in re.split(r",\s*(?=input)|(?<=clk),", m[7]):
            w = re.search(r"\[(\d+):0\]", part)
            for sig in re.findall(r"\b(?!input\b|logic\b)([a-z_]\w*)\b", re.sub(r"\[.*?\]", "", part)):
                widths[sig] = int(w[1]) + 1 if w else 1
        widths.pop("clk")
        waves = [dict(kv.split("=") for kv in t.split()) for t in (m[4], m[5])]
        order = list(waves[0])
        if "rst" not in order:
            widths.pop("rst")
        assert set(order) == set(widths) == set(waves[1]), (name, order, widths)
        assert all(len(v) == LEN for w in waves for v in w.values()), (name, waves)
        r = re.search(rf"^module r_{name} \((.*?)\);\n(.*?)^endmodule", reg, re.M | re.S)
        assert r and re.sub(r"\s+", " ", r[1]) == re.sub(r"\s+", " ", m[7]), f"{name}：两种写法的端口不一样"
        strip = lambda t: "\n".join(x[4:] if x.startswith("    ") else x for x in t.rstrip("\n").split("\n"))      # noqa: E731
        out.append({"name": name, "group": group, "title": m[3], "good": waves[0], "bad": waves[1], "at": int(m[6]),
                    "width": {s: widths[s] for s in order}, "sva": strip(m[8]), "reg": strip(r[2])})
    return out


def vectors(r: dict, n: int, rng: random.Random) -> list[int]:
    """一条规矩的全部激励：第 0 段是好的，第 1 段是坏的，后面 n 段随机。每个周期一个整数，信号从低位往高位排。"""
    def pack(vals: dict[str, int]) -> int:
        word, at = 0, 0
        for s, w in r["width"].items():
            word |= (vals[s] & ((1 << w) - 1)) << at
            at += w
        return word
    out = []
    for wave in (r["good"], r["bad"]):
        out += [0] * GAP + [pack({s: int(v[i], 16) for s, v in wave.items()}) for i in range(LEN)]
    for _ in range(n):
        p = {s: rng.choice((0.1, 0.3, 0.5, 0.7, 0.9)) for s in r["width"]}          # 一位的：这么大的机会是 1；多位的：这么大的机会不变
        last = {s: rng.getrandbits(w) for s, w in r["width"].items()}
        for _i in range(GAP + LEN):
            for s, w in r["width"].items():
                last[s] = int(rng.random() < p[s]) if w == 1 else last[s] if rng.random() < p[s] else rng.getrandbits(w)
            out.append(pack(last))
    return out


def harness(rs: list[dict], total: int) -> str:
    """测试台：每条规矩一块存储器，每个周期取一个字，拆开接到两种写法上。下降沿换，上升沿采样。"""
    t = ["`timescale 1ns/1ps", "module rec_tb;", "    logic clk = 1'b0, rst;", "    int   k   = 0;", "    always #5 clk = ~clk;",
         "    always @(negedge clk) k <= k + 1;", f"    assign rst = (k % {GAP + LEN}) < {GAP};", f"    initial begin repeat ({total}) @(posedge clk); #1 $finish(0); end"]
    for r in rs:
        n, at, pins = r["name"], 0, []
        for s, w in r["width"].items():
            pins.append(f".{s}(w_{n}[{at + w - 1}:{at}])")
            at += w
        if "rst" not in r["width"]:
            pins.append(".rst")
        t += [f"    logic [31:0] m_{n} [0:{total}], w_{n};", f"    initial $readmemh(\"build/recipes/{n}.hex\", m_{n});", f"    assign w_{n} = m_{n}[k];",
              f"    r_{n} u_r_{n} (.clk, {', '.join(pins)});", "`ifdef WITH_SVA", f"    s_{n} u_s_{n} (.clk, {', '.join(pins)});", "`endif"]
    return "\n".join(t + ["endmodule", ""])


def reports(text: str, tool: str) -> dict[tuple[str, str], set[int]]:
    """仿真输出 → {(写法, 名字): 在哪些周期报告过}。"""
    pat = r"\[(\d+)\] %Error: \S+: Assertion failed in rec_tb\.u_([sr])_(\w+)" if tool == "verilator" else r"ERROR: [^\n]*\n\s+Time: (\d+)\s+Scope: rec_tb\.u_([sr])_(\w+)"
    out: dict[tuple[str, str], set[int]] = {}
    for t, form, name in re.findall(pat, text):
        out.setdefault((form, name), set()).add((int(t) - 5000) // 10000)            # 时间按 ps 打印；第 k 个上升沿在 10k + 5 ns
    return out


def main(argv: list[str]) -> int:
    n = int(argv[argv.index("-n") + 1]) if "-n" in argv else 400
    rs, rng = load(), random.Random(1)
    W.mkdir(parents=True, exist_ok=True)
    total = (2 + n) * (GAP + LEN)
    for r in rs:
        (W / f"{r['name']}.hex").write_text("\n".join(f"{v:x}" for v in [*vectors(r, n, rng), 0]) + "\n", encoding="utf-8")
    (W / "rec_tb.sv").write_text(harness(rs, total), encoding="utf-8")
    tb = "build/recipes/rec_tb.sv"
    rc, out = verilator("recipes", "rec_tb", ["verif/recipes_sva.sv", "verif/recipes_reg.sv", tb], ["-DWITH_SVA"], ["+verilator+error+limit+100000000"])
    vl = reports(out, "verilator")
    if not vl:
        print(out[-2000:])
        return 1
    rc, out = icarus("recipes", "rec_tb", ["verif/recipes_reg.sv", tb])
    iv = reports(out, "icarus")
    asserts = REG.read_text(encoding="utf-8").count(" assert (")
    rc, out = sh(["yosys", "-p", "read_verilog -sv -formal verif/recipes_reg.sv; proc; check -assert; select -count t:$assert t:$check"])
    m = re.search(r"^(\d+) objects\.$", out, re.M)
    yosys_ok = rc == 0 and m is not None and int(m[1]) == asserts and "Warning" not in out

    bad = 0
    for r in rs:
        s, g, i = vl.get(("s", r["name"]), set()), vl.get(("r", r["name"]), set()), iv.get(("r", r["name"]), set())
        span = GAP + LEN
        first = [sorted(k % span - GAP for k in s if k // span == seg) for seg in (0, 1)]
        r["ok"] = first == [[], [r["at"]]] and s == g == i
        r["reports"] = len(s)
        if not r["ok"]:
            bad += 1
            odd = sorted(s ^ g)[:3]
            print(f"FAIL  {r['name']}：好 {first[0]} 坏 {first[1]}（应当 [{r['at']}]）；SVA {len(s)} 次，寄存器 {len(g)} 次，Icarus {len(i)} 次；最早的不同 "
                  + "，".join(f"第 {k // span} 段第 {k % span - GAP} 拍" for k in odd))
    if "--json" in argv:
        print(json.dumps(rs, ensure_ascii=False))
        return 1 if bad or not yosys_ok else 0
    print(f"PASS  {len(rs)} 条规矩，每条两种写法，{n} 段随机波形逐个周期对账：Verilator 里两种写法一致，寄存器写法在 Icarus 里也一致" if not bad
          else f"FAIL  {len(rs)} 条规矩里有 {bad} 条对不上")
    print(f"{'PASS' if yosys_ok else 'FAIL'}  寄存器写法的 {asserts} 条断言，Yosys 都读得进去" + ("" if yosys_ok else f"\n{out[-800:]}"))
    return 1 if bad or not yosys_ok else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

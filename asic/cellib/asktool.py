#!/usr/bin/env python3
"""把十种“自己拼更小”的功能写成 RTL，交给 Yosys 和 ABC，看它挑了什么。

    python3 asktool.py               每个功能单独综合三次，三份 ABC 脚本（make asktool）
    python3 asktool.py --json        给写表的脚本用

综合时能用的单元和“综合到标准单元”一章相同（不用 lpflow、clk 开头的）。
三份脚本：
    默认        abc -liberty …，Yosys 自带的那一份，不给时间目标。映射那一步是 &dch -f; &nf
    给目标      同一份脚本，加 -D 100000（100 ns，怎样拼都来得及）
    只看面积    strash; dc2; dch; map -a，ABC 里更早的映射命令
"""
from __future__ import annotations

import json
import re
import subprocess
import sys

from bargain import cheapest, build, functions
from env import tool_env
from lib import B, canon, inputs, load, outputs, pdks, sites, truth

NAMES = ["xor3_1", "xnor3_1", "a21bo_1", "o21ba_1", "nand4bb_1", "nor4bb_1", "or4b_1", "or3b_1", "and3b_1", "and4b_1"]


def verilog(f: str) -> str:
    """Liberty 的 function 写成 SystemVerilog 的式子。"""
    return f.replace("!", "~")


def ask(names: list[str]) -> list[dict]:
    p, L = pdks.get("sky130"), load()
    lib = pdks.corner_file(p, "tt")
    B.mkdir(exist_ok=True)
    small, exe = functions(L), build()
    src = "\n".join(f"module m_{n} (input logic {', '.join(inputs(L[n]))}, output logic y);\n    assign y = {verilog(L[n]['pins'][outputs(L[n])[0]]['function'])};\nendmodule" for n in names)
    (B / "asktool.sv").write_text(src + "\n", encoding="utf-8")
    dont = " ".join(f"-dont_use {x}" for x in p["dont_use"])
    got = {}
    (B / "asktool.abc").write_text("strash\ndc2\ndch\nmap -a\n", encoding="utf-8")
    for key, opt in (("free", ""), ("loose", "-D 100000"), ("area", f"-script {B / 'asktool.abc'}")):
        got[key] = synth(f"read_verilog -sv {B / 'asktool.sv'}\nproc\nopt\ntechmap\nopt\nabc -liberty {lib} {opt} {dont}\nopt_clean -purge\nwrite_json {B / 'asktool.json'}\n", names)
    out = []
    for n in names:
        c = L[n]
        best = cheapest((len(inputs(c)), canon(truth(c, outputs(c)[0]), len(inputs(c)))), small, exe)[0]
        out.append({"cell": n, "sites": sites(c), "best": best, **{k: {"used": u[n], "sites": sum(sites(L[x]) for x in u[n])} for k, u in got.items()}})
    return out


def synth(script: str, names: list[str]) -> dict[str, list[str]]:
    """跑一次 Yosys，返回每个模块用了哪些单元。"""
    (B / "asktool.ys").write_text(script, encoding="utf-8")
    r = subprocess.run(["yosys", "-q", str(B / "asktool.ys")], env=tool_env(), capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if r.returncode:
        sys.exit("yosys 出错：\n" + (r.stdout + r.stderr)[-1500:])
    mods = json.loads((B / "asktool.json").read_text(encoding="utf-8"))["modules"]
    return {n: sorted(re.sub(r"^sky130_fd_sc_hd__", "", x["type"]) for x in mods[f"m_{n}"]["cells"].values()) for n in names}


def main(argv: list[str]) -> int:
    rows = ask(NAMES)
    if "--json" in argv:
        print(json.dumps(rows))
        return 0
    print("  功能     现成的  最省的   默认脚本        默认脚本，加 -D 100000      dch; map -a")
    for r in rows:
        a, b, c = r["free"], r["loose"], r["area"]
        print(f"  {r['cell']:<10}{r['sites']:>3}{r['best']:>8}{a['sites']:>8}  {' + '.join(a['used']):<11}{b['sites']:>4}  {' + '.join(b['used']):<20}{c['sites']:>4}  {' + '.join(c['used'])}")
    for k, zh in (("free", "默认脚本"), ("loose", "默认脚本，加 -D 100000"), ("area", "dch; map -a")):
        print(f"{zh}：照用现成单元的 {sum(r['cell'] in r[k]['used'] for r in rows)} 个，和最省的一样大的 {sum(r[k]['sites'] == r['best'] for r in rows)} 个")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

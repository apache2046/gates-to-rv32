#!/usr/bin/env python3
"""双发射要付多少面积、慢多少（make cost、make growth 调用）。

用法：python3 -B cost.py cost|growth [--json] [--fresh]
  cost     单发射（DUAL=0）和双发射各要多少个晶体管，花在哪些模块上；放进 ECP5-25 各能跑多快
  growth   宽度从 1 到 4，forwarding 网络和寄存器堆各要多少个比较器、多少个晶体管、几级门
晶体管的数法和 make area 相同（Yosys 的 stat -tech cmos），只给测试台看的退休口、性能计数不算在内。
“级数”用 Yosys 的 ltp 数：综合成与非门、或非门、反相器以后，最长的一条路上有几个门。
结果记在 build/cost.json，源文件没有变就直接用上次的。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from env import tool_env  # noqa: E402

FILES = re.sub(r"\$\(COMMON\)", "../common", re.search(r"^RTL\s*=\s*((?:.*\\\n)*.*)$", (HERE / "Makefile").read_text(encoding="utf-8"), re.M).group(1)).replace("\\\n", " ").split()
CMOS = "dfflegalize -cell $_DFF_P_ x; abc -g cmos; opt_clean -purge; stat -tech cmos"
# 模块的实例名 → 表里的一行
PARTS = [("取指：队列", ["u_iq"]), ("取指：两张 BTB", ["u_btb0", "u_btb1"]), ("ID：译码", ["u_id0", "u_id1", "u_rule"]), ("寄存器堆", ["u_regs"]), ("forwarding", ["u_fwd"]),
         ("EX：ALU、分支", ["u_ex0", "u_ex1"]), ("乘除部件", ["u_md"]), ("MEM：异常、对齐", ["u_mem0", "u_mem1", "u_lsu"]), ("CSR", ["u_csr"])]


class Store:
    def __init__(self, fresh: bool):
        self.path = HERE / "build/cost.json"
        self.path.parent.mkdir(exist_ok=True)
        self.d = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() and not fresh else {}
        h = hashlib.sha256(Path(__file__).read_bytes() + (ROOT / ".tools/oss-cad-suite/VERSION").read_bytes())
        for f in FILES + ["tb/depth_top.sv"]:
            h.update((HERE / f).read_bytes())
        self.base = h.hexdigest()[:16]

    def get(self, what: str, make):
        k = f"{self.base} {what}"
        if k not in self.d:
            res = make()
            self.d[k] = res
            self.path.write_text(json.dumps(self.d, ensure_ascii=False), encoding="utf-8")
        return self.d[k]


def yosys(script: str) -> str:
    p = subprocess.run(["yosys", "-p", script], cwd=HERE, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        sys.exit(p.stdout[-1500:])
    return p.stdout


def transistors(out: str) -> dict[str, int]:
    """stat 的输出 → 模块名: 晶体管数（包含它里面的模块）。"""
    text = out[out.rindex("Printing statistics"):]
    return {n: int(m.group(1)) for n, body in re.findall(r"^=== (\S+) ===$(.*?)(?=^===|\Z)", text, re.M | re.S) if (m := re.search(r"transistors.*?:\s*(\d+)", body))}


def core(dual: int) -> dict:
    """整颗核。total：全部打平以后一起综合。parts：保留层次，每个实例各综合各的（跨不过模块的边界，所以加起来略大一点）。

    单发射的 1 号槽永远是空的。打平以后 Yosys 自己看得出来；分模块综合时看不出：停着的那个周期，操作数经过 forwarding
    又存回原处，绕成一个跨模块的环，谁也不要它，谁也不敢删它。所以这时直接告诉它 1 号槽恒为 0，再拿总数来对账。"""
    head = f"read_verilog -sv {' '.join(FILES)}; hierarchy -check -top core_dual -chparam DUAL {dual}; rename -top core_dual; proc; " \
           + "".join(f"delete -output core_dual/w:{n}; " for n in ("ret0", "ret1", "perf"))
    flat = yosys(head + f"flatten; synth -top core_dual; {CMOS}")
    total = max(transistors(flat).values())
    ff = int(re.findall(r"(\d+)\s+\$_DFF_P_", flat[flat.rindex("Printing statistics"):])[-1])
    loop = "opt -full; opt_hier; opt_clean -purge; " * 4                       # uniquify：每个实例一份拷贝，1 号槽恒为空才传得进去
    empty = "" if dual else "cd core_dual; connect -set id_ex1 0; connect -set ex_mem1 0; connect -set mem_wb1 0; cd ..; "
    tree = transistors(yosys(head + f"uniquify; {empty}{loop} synth -top core_dual -run begin:fine; {loop} synth -top core_dual -run fine:; {loop} {CMOS}"))
    parts = {zh: sum(tree.get(f"core_dual.{i}", 0) for i in inst) for zh, inst in PARTS}
    parts["级间寄存器和其余的控制"] = tree["core_dual"] - sum(parts.values())
    if not 0.99 * total <= tree["core_dual"] <= 1.05 * total:
        sys.exit(f"DUAL={dual}：各部分加起来是 {tree['core_dual']}，打平以后是 {total}，差得太多，这样分不可信")
    return {"total": total, "ff": ff, "parts": parts}


def fpga(dual: int) -> dict:
    name = f"cost_dual{dual}"
    p = subprocess.run([sys.executable, "-B", "tb/fpga.py", "ecp5", "--files", " ".join(FILES), f"--defs=-DCORE=core_dual '-DCORE_PARAMS=,.DUAL({dual})'", "--name", name, "--seeds", "5"],
                       cwd=HERE, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    m = re.search(r"最高频率：([\d.]+) MHz（\d+ 个种子：([\d.、]+)）", p.stdout)
    if p.returncode or not m:
        sys.exit(p.stdout[-1500:])
    used = {zh: int(n) for zh, n in re.findall(r"([^，：\n]+?) (\d+) / \d+", p.stdout.split("\n")[0])}
    return {"mhz": float(m.group(1)), "all": [float(x) for x in m.group(2).split("、")], "lut": used["查找表"], "ff": used["触发器"]}


def block(top: str, params: str) -> dict:
    """单独综合一个模块：晶体管数和级数。"""
    out = yosys(f"read_verilog -sv {top}.sv; hierarchy -top {top} {params}; rename -top {top}; synth -flatten -top {top}; {CMOS}; tee -o build/growth_{top}.txt ltp -noff")
    return {"t": max(transistors(out).values()), "levels": int(re.search(r"Longest topological path in \S+ \(length=(\d+)\)", out).group(1))}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["cost", "growth"])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    a = ap.parse_args()
    st = Store(a.fresh)
    if a.what == "cost":
        jobs = [("core", 0), ("core", 1), ("fpga", 0), ("fpga", 1)]
        got = {j: st.get(f"{j[0]} {j[1]}", lambda j=j: (core if j[0] == "core" else fpga)(j[1])) for j in jobs}
        one, two = got["core", 0], got["core", 1]
        data = {"single": {**one, "fpga": got["fpga", 0]}, "dual": {**two, "fpga": got["fpga", 1]}}
        if not a.json:
            print(f"{'':<4}单发射   双发射   多出来   （晶体管）")
            for zh in one["parts"]:
                x, y = one["parts"][zh], two["parts"][zh]
                print(f"{x:>8} {y:>8} {y - x:>+8}   {zh}")
            print(f"{one['total']:>8} {two['total']:>8} {two['total'] - one['total']:>+8}   整颗核，打平以后一起综合（{100 * (two['total'] / one['total'] - 1):+.1f} %）；触发器 {one['ff']} 和 {two['ff']} 个")
            for zh, r in (("单发射", data["single"]["fpga"]), ("双发射", data["dual"]["fpga"])):
                print(f"ECP5-25 {zh}：查找表 {r['lut']}，触发器 {r['ff']}，最高频率 {r['mhz']:.1f} MHz（5 个种子：{'、'.join(f'{x:.1f}' for x in r['all'])}）")
    else:
        rows = []
        for w in (1, 2, 3, 4):
            f = st.get(f"fwd {w}", lambda: block("fwdnet", f"-chparam OPS {2 * w} -chparam SRCS {2 * w}"))
            r = st.get(f"rf {w}", lambda: block("regfile2", f"-chparam READS {2 * w} -chparam WRITES {w}"))
            rows.append({"width": w, "compare": 4 * w * w, "fwd": f, "rf": r})
        data = {"rows": rows}
        if not a.json:
            print("宽度  forwarding：比较器  晶体管  级数    寄存器堆：读写口  晶体管  级数")
            for r in rows:
                w = r["width"]
                print(f"{w:>3}{r['compare']:>18}{r['fwd']['t']:>9}{r['fwd']['levels']:>6}{f'{2 * w} 读 {w} 写':>17}{r['rf']['t']:>10}{r['rf']['levels']:>6}")
    if a.json:
        print(json.dumps(data, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""每一段的组合逻辑有多深：从每一组寄存器出发，最长要穿过几级门（make stages 调用）。

用法：python3 -B stages.py --files "a.sv b.sv" --defs "-DCORE=core_pipe" --core core_pipe [--json]
办法和 make depth 一样：处理器 + 64 个字的存储器，综合成与门、选择器这样的通用门，不让工具重新组织逻辑，然后数级数。
多做的一步是按“从哪一组寄存器出发”分开数：流水线里，一段的逻辑正好从它前面那组级间寄存器出发。
单周期处理器只有一条从头到尾的长路，改为报告这条路走到每个关口时已经过了几级。
"""
from __future__ import annotations

import argparse
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from env import tool_env  # noqa: E402

# 流水线：段 → 从哪些寄存器出发
STAGES = {"IF": [r"^dut\.pc$"], "ID": [r"^dut\.if_id$"], "EX": [r"^dut\.id_ex$"], "MEM": [r"^dut\.ex_mem$"], "WB": [r"^dut\.mem_wb$"]}
# 单周期：路过的关口，走到这几个信号就算一件事做完了
GATES = [("取指", [r"^dut\.insn$"]), ("译码、读寄存器", [r"^dut\.ctrl$", r"^dut\.imm$", r"^dut\.rs[12]_data$", r"^dut\.alu_[ab]$"]), ("执行", [r"^dut\.alu_y$"]),
         ("访存", [r"^dut\.load_data$"]), ("写回", [])]


class Netlist:
    def __init__(self, path: Path):
        m = next(v for v in json.loads(path.read_text(encoding="utf-8"))["modules"].values() if v["attributes"].get("top"))
        self.names: dict[str, list] = {n.replace("\\", ""): v["bits"] for n, v in m["netnames"].items()}
        self.gates: dict[int, list[int]] = {}                   # 输出的那一位 → 输入的各位
        self.regs: list[tuple[int, list[int]]] = []             # 触发器：(Q, [D、使能、复位])
        for c in m["cells"].values():
            t, con = c["type"], c["connections"]
            if t == "$scopeinfo":
                continue
            out = "Q" if "DFF" in t or "DLATCH" in t else "Y"
            ins = [b for p, bits in con.items() if p not in (out, "C") for b in bits if isinstance(b, int)]
            for b in con[out]:
                if out == "Q":
                    self.regs.append((b, ins))
                else:
                    self.gates[b] = ins
        self.order = self._sort()

    def _sort(self) -> list[int]:
        """按先后排好：一个门的输入都排在它前面。"""
        seen, order = set(), []
        for root in self.gates:
            stack = [(root, iter(self.gates[root]))] if root not in seen else []
            seen.add(root)
            while stack:
                b, it = stack[-1]
                for x in it:
                    if x in self.gates and x not in seen:
                        seen.add(x)
                        stack.append((x, iter(self.gates[x])))
                        break
                else:
                    order.append(b)
                    stack.pop()
        return order

    def bits(self, patterns: list[str]) -> set[int]:
        return {b for n, bits in self.names.items() if any(re.search(p, n) for p in patterns) for b in bits if isinstance(b, int)}

    def levels(self, sources: set[int] | None) -> dict[int, int]:
        """从 sources 出发（None：从所有寄存器和输入出发），到每一位最长要过几级门。到不了的不列。"""
        lv = {b: 0 for b in sources} if sources is not None else {}
        for b in self.order:
            if sources is not None and b in sources:
                continue
            got = [lv[x] for x in self.gates[b] if x in lv] if sources is not None else [lv.get(x, 0) for x in self.gates[b]]
            if got:
                lv[b] = 1 + max(got)
        return lv


def owner(net: Netlist, bit: int) -> str:
    """一个触发器的名字：能对上 RTL 里哪个寄存器就用哪个（名字最短的那个）。"""
    best = [n for n, bits in net.names.items() if bit in bits and not n.startswith("$")]
    return min(best, key=len) if best else "?"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--files", required=True)
    ap.add_argument("--defs", default="")
    ap.add_argument("--core", required=True)
    ap.add_argument("--name", default="")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    out = Path("build") / f"stages_{a.name or a.core}.json"
    out.parent.mkdir(exist_ok=True)
    files = " ".join(a.files.split() + [str(ROOT / "cpu/tb/depth_top.sv")])
    r = subprocess.run(["yosys", "-q", "-p", f"read_verilog -sv {' '.join(shlex.split(a.defs))} {files}; synth -top depth_top -flatten -noabc; write_json {out}"],
                       env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-800:] + r.stderr[-800:])
        return 1
    net = Netlist(out)
    ends = {q: ins for q, ins in net.regs}
    if a.core == "core_single":
        lv = net.levels(None)
        total = max(max((lv.get(x, 0) for x in ins), default=0) for ins in ends.values())
        rows, prev = [], 0
        for name, pats in GATES:
            at = max(lv.get(b, 0) for b in net.bits(pats)) if pats else total
            rows.append({"stage": name, "levels": at - prev, "at": at})
            prev = at
        res = {"core": a.core, "total": total, "steps": rows}
    else:
        rows = []
        for s, pats in STAGES.items():
            lv = net.levels(net.bits(pats))
            q, n = max(((q, max((lv.get(x, 0) for x in ins), default=0)) for q, ins in ends.items()), key=lambda t: t[1])
            rows.append({"stage": s, "levels": n, "to": owner(net, q)})
        # 综合之后，每组级间寄存器真正剩下多少只触发器：没有人用的那些位（退休记录、用过的控制信号）都被删掉了
        kept = {g: len(set(net.names[f"dut.{g}"]) & set(ends)) for g in ("if_id", "id_ex", "ex_mem", "mem_wb")}
        res = {"core": a.core, "total": max(r["levels"] for r in rows), "steps": rows, "kept": kept}
    if a.json:
        print(json.dumps(res, ensure_ascii=False))
        return 0
    if a.core == "core_single":
        print(f"单周期：一条从头走到尾的路，共 {res['total']} 级门")
        for r in rows:
            print(f"  {r['levels']:>4} 级，累计 {r['at']:>2} 级  {r['stage']}")
    else:
        print(f"五段各自最长的路（从这一段前面的寄存器出发，时钟周期由最长的 {res['total']} 级决定）")
        for r in rows:
            print(f"  {r['stage']:<4}{r['levels']:>4} 级，到 {r['to']}")
        print("综合之后，级间寄存器各剩多少只触发器：" + "，".join(f"{k.upper().replace('_', '/')} {v}" for k, v in res["kept"].items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())

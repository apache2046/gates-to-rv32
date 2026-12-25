"""把门级网表读成一张图：哪个单元驱动哪根线，哪根线又接到哪些单元。

sta.py 用它做两件 OpenSTA 不管的事：
  · 路径中间的线，综合以后都叫 _1234_ 这种名字，看不出是 RTL 里的什么。那就换个问法：
    走到这一级为止，结果已经和哪些寄存器有关？每一级新汇进来的寄存器，正好说明这一级在做什么；
  · 数一数从起点到终点一共有多少条不同的路。
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "tools")]
import libview  # noqa: E402
import pdks  # noqa: E402
from svstruct import Structs  # noqa: E402

# 直接接到输出端口、或者直接接进下级模块的寄存器，网表里留下的是那一头的名字
ALIAS = {"imem_addr": "pc", "dmem_addr": "ex_mem.result", "dmem_wdata": "ex_mem.store_data", "dut.u_alu.op": "id_ex.ctrl.alu_op", "dut.ex_sys": "id_ex.sys", "dut.u_csr.wen": "ex_mem.sys.csr_wen"}
# 指令字里的几段另有名字；rd、rs1 这些和指令字里的那几位总是一样，综合时合并成了一份
INSN = {**{k: f"rd[{k - 7}]" for k in range(7, 12)}, **{k: f"funct3[{k - 12}]" for k in range(12, 15)}, **{k: f"rs1[{k - 15}]" for k in range(15, 20)}, **{k: f"rs2[{k - 20}]" for k in range(20, 25)}}


def clean(net: str) -> str:
    return re.sub(r"\s+", "", net.replace("\\", ""))


class Graph:
    def __init__(self, netlist: Path, lib: Path, rtl: list[Path]):
        p = pdks.get("sky130")
        cells = {c["name"]: c for c in libview.load(lib)["cells"]}
        text = netlist.read_text(encoding="utf-8")
        self.structs = Structs([f for f in rtl if f.exists()])
        self.out: dict[str, set[str]] = {}                       # 单元类型 → 输出引脚
        self.seq: set[str] = set()                               # 时序单元的类型
        for name, c in cells.items():
            self.out[name] = {q["name"] for q in c["pins"] if q["direction"] == "output"}
            if c["kind"] in ("ff", "latch", "cg"):
                self.seq.add(name)
        self.cells: dict[str, tuple[str, dict[str, str]]] = {}   # 实例名 → (类型, {引脚: 线})
        self.driver: dict[str, tuple[str, str]] = {}             # 线 → (实例, 引脚)
        self.short = lambda t: pdks.short_of(p, t)
        for t, inst, pins in re.findall(r"^  (sky130_\w+) (\S+(?: \[\d+\])?_?\S*)\s*\(\n(.*?)\n  \);", text, re.M | re.S):
            conn = {m[0]: clean(m[1]) for m in re.findall(r"\.(\w+)\((.*?)\)(?:,|$)", pins, re.M)}
            inst = clean(inst)
            self.cells[inst] = (t, conn)
            for q in self.out[t]:
                if q in conn:
                    self.driver[conn[q]] = (inst, q)
        # Yosys 会写 “assign 端口 = 线;”
        self.same = {clean(a): clean(b) for a, b in re.findall(r"^  assign (.+?) = (.+?);", text, re.M)}
        self.inputs = {clean(m[1]) for m in re.findall(r"^  input (\[[^\]]+\] )?(\S+) ?;", text, re.M)}
        self._support: dict[str, frozenset[str]] = {}

    # ── 名字 ──
    def reg(self, net: str) -> str:
        """寄存器的输出线 → RTL 里的名字：dut.mem_wb[291] → mem_wb.rd[2]，imem_addr[3] → pc[3]"""
        net = self.same.get(net, net)
        m = re.fullmatch(r"([\w.]+)(\[\d+\])?", net)
        if m and m.group(1) in ALIAS:
            return ALIAS[m.group(1)] + (m.group(2) or "")
        name = self.structs.decode(net)
        m = re.fullmatch(r"(id_ex|ex_mem|mem_wb)(?:\.ret)?\.insn\[(\d+)\]", name)
        return f"{m.group(1)}.{INSN[int(m.group(2))]}" if m and int(m.group(2)) in INSN else name

    def field(self, net: str) -> str:
        """去掉最后的位号：id_ex.rs1_data[7] → id_ex.rs1_data"""
        return re.sub(r"(\[\d+\])+$", "", self.reg(net))

    # ── 一根线和哪些起点有关 ──
    def is_start(self, net: str) -> bool:
        d = self.driver.get(net)
        return d is None or self.cells[d[0]][0] in self.seq

    def fanin(self, net: str) -> list[str]:
        inst, _ = self.driver[net]
        t, conn = self.cells[inst]
        return [n for q, n in conn.items() if q not in self.out[t]]

    def support(self, net: str) -> frozenset[str]:
        """从这根线往回走，能走到的全部起点（触发器的输出、输入端口）。"""
        todo = [net]
        while todo:
            n = todo[-1]
            if n in self._support:
                todo.pop()
                continue
            if self.is_start(n):
                self._support[n] = frozenset([n]) if not n.startswith("1'") else frozenset()
                todo.pop()
                continue
            src = self.fanin(n)
            miss = [s for s in src if s not in self._support]
            if miss:
                todo += miss
                continue
            self._support[n] = frozenset().union(*(self._support[s] for s in src))
            todo.pop()
        return self._support[net]

    def fields(self, net: str) -> Counter:
        """support 按寄存器的字段归类：{"id_ex.rs1_data": 32, "mem_wb.rd": 5, …}"""
        return Counter(self.field(n) for n in self.support(net))

    # ── 数路径 ──
    def count(self) -> dict:
        """每根线：从任何起点走到它有几条不同的路。终点是触发器的数据脚和输出端口。"""
        ways: dict[str, int] = {}

        def of(net: str) -> int:
            todo = [net]
            while todo:
                n = todo[-1]
                if n in ways:
                    todo.pop()
                    continue
                if self.is_start(n):
                    ways[n] = 0 if n.startswith("1'") else 1
                    todo.pop()
                    continue
                src = self.fanin(n)
                miss = [s for s in src if s not in ways]
                if miss:
                    todo += miss
                    continue
                ways[n] = sum(ways[s] for s in src)
                todo.pop()
            return ways[net]

        total, ends = 0, 0
        for t, conn in self.cells.values():
            if t in self.seq:
                for q, n in conn.items():
                    if q not in self.out[t] and q not in ("CLK", "GATE", "GATE_N", "CLK_N"):
                        total += of(n)
                        ends += 1
        comb = sum(t not in self.seq for t, _ in self.cells.values())
        arcs = sum(len(conn) - len(self.out[t]) for t, conn in self.cells.values() if t not in self.seq)
        return {"paths": total, "ends": ends, "comb": comb, "arcs": arcs}

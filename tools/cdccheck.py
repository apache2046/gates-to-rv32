#!/usr/bin/env python3
"""cdccheck：跨时钟域的结构检查。不跑仿真，只看综合出来的网表：哪些触发器的数据来自另一个时钟的触发器，中间有没有按规矩过同步器。

    python3 tools/cdccheck.py NETLIST.json --top NAME [--async go,wdog] [--waive waive/NAME.txt] [--strict]
        NETLIST.json   由 Yosys 写出，见 labs/common.mk 里的 clocks-% 和 labs/cdc/Makefile 里的 cdc-%（给触发器加 keep，免得综合把两只“看上去一样”的触发器合并）
        --async        这些输入引脚和哪个时钟都没有关系（工具自己看不出来，要由人告诉它）
        --waive        已经说明过理由的地方：每行 “类别 | 从 → 到 | 理由”；写成 “类别 | * → * | 理由” 时管这一类的全部
        --strict       还有没说明的地方，或者有一条理由已经对不上任何地方，就以失败退出

每一处跨越归到这几类里的一类：
    已同步                  从源触发器（或引脚）直接到第一级，第一级只接第二级，第二级之后才有人用
    同步器前面有逻辑        后面是像样的同步器，但进去之前经过了门：门的输出会有毛刺
    只有一级                直接接到对面的触发器上，可是它的输出马上就被用掉了
    使能采样                直接接到对面的触发器上，什么时候采由那边的使能决定：要说明“使能有效时数据早已稳定”
    未同步                  经过一堆逻辑进了对面的触发器
另外还报告：
    同步了不止一次          同一个信号过了几个同步器，几份结果可能差一拍
    汇聚                    几个分别同步过来的信号，又在同一处逻辑里碰头（同一条总线的各位另有提醒）
    复位域                  源触发器会被一个异步复位随时清掉，目的触发器却不受这个复位管
    复位没有同步            触发器的异步复位直接来自引脚或者别的时钟域：松开的时刻和时钟无关
    输出混了两个域          一个输出引脚同时取决于两个时钟域的触发器
它看不懂协议：握手的数据是不是真的稳定、格雷码是不是真的一次只变一位，要另外证明。
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

FLOP = re.compile(r"^\$_(S?DFF(E|CE|SR|SRE)?|DLATCH(SR)?)_")
ASYNC = re.compile(r"^\$_(DFF(E|SR|SRE)?|DLATCH(SR)?)_")       # 这些类型的 R / S 引脚是异步的
ORDER = ["未同步", "只有一级", "同步器前面有逻辑", "使能采样", "已同步"]


def star(name: str) -> str:
    """wgray[3] → wgray[*]：同一组的各位归到一起。"""
    return re.sub(r"\[\d+\]", "[*]", name)


def pad(s: str, width: int) -> str:
    return s + " " * max(0, width - sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in s))


class Net:
    """打平以后的网表：谁驱动哪根线，谁用它，每只触发器属于哪个时钟、受哪个异步复位管。"""

    def __init__(self, path: str, top: str, pins: list[str]):
        mod = json.loads(Path(path).read_text())["modules"][top]
        self.cells, self.label = mod["cells"], {}
        for name, net in mod["netnames"].items():                       # 一根线有几个名字时，用 RTL 里最短的那个
            hidden, off = bool(net.get("hide_name", 0)) or name.startswith("$"), int(net.get("offset", 0))
            for k, b in enumerate(net["bits"]):
                text = f"{name}[{k + off}]" if len(net["bits"]) > 1 else name
                if isinstance(b, int):
                    self.label[b] = min(self.label.get(b, (True, 999, "")), (hidden, len(text), text))
        self.driver, self.loads = {}, defaultdict(list)
        for cname, c in self.cells.items():
            for port, bits in c["connections"].items():
                for b in bits:
                    if isinstance(b, int) and c["port_directions"][port] == "output":
                        self.driver[b] = cname
                    elif isinstance(b, int):
                        self.loads[b].append((cname, port))
        ports = {d: {b: p for p, q in mod["ports"].items() if q["direction"] == d for b in q["bits"] if isinstance(b, int)} for d in ("input", "output")}
        self.in_port, self.out_port = ports["input"], ports["output"]
        self.flops = {n: c for n, c in self.cells.items() if FLOP.match(c["type"])}
        self.dom = {n: self.nm(self.pin(n, "C" if "C" in c["connections"] else "E")) for n, c in self.flops.items()}
        self.q = {n: self.pin(n, "Q") for n in self.flops}
        self.name = {n: self.nm(self.q[n]) for n in self.flops}
        self.memo = {}
        for p in pins:                                                  # 异步的引脚：当成自成一个时钟域的源
            if p not in self.in_port.values():
                sys.exit(f"没有叫 {p} 的输入引脚")
            self.dom["@" + p], self.name["@" + p] = "引脚", p

    def pin(self, cell: str, port: str):
        return self.cells[cell]["connections"][port][0]

    def nm(self, b) -> str:
        return self.label[b][2] if b in self.label else f"n{b}"

    def cone(self, bit) -> tuple[frozenset, bool]:
        """往回追到触发器或引脚为止：（源的集合，中间有没有逻辑）。引脚写成 @名字。"""
        if not isinstance(bit, int):
            return frozenset(), False
        if bit not in self.memo:
            self.memo[bit] = (frozenset(), False)                       # 防环
            if bit in self.in_port:
                self.memo[bit] = (frozenset(["@" + self.in_port[bit]]), False)
            elif self.driver.get(bit) in self.flops:
                self.memo[bit] = (frozenset([self.driver[bit]]), False)
            elif bit in self.driver:
                c = self.cells[self.driver[bit]]
                self.memo[bit] = (frozenset(s for port, bits in c["connections"].items() if c["port_directions"][port] == "input"
                                            for b in bits for s in self.cone(b)[0]), True)
        return self.memo[bit]

    def is_async(self, n: str) -> bool:
        return bool(ASYNC.match(self.cells[n]["type"]))

    def wipers(self, n: str, seen=()) -> frozenset:
        """哪些引脚能在任意时刻（不等时钟）把触发器 n 清掉。经过复位同步器也算：它的“有效”仍然是异步的。"""
        if n.startswith("@") or not self.is_async(n) or n in seen:
            return frozenset()
        out = set()
        for port in ("R", "S"):
            if port in self.cells[n]["connections"]:
                for s in self.cone(self.pin(n, port))[0]:
                    out |= {s[1:]} if s.startswith("@") else self.wipers(s, (*seen, n))
        return frozenset(out)

    def walks_one(self, n: str) -> bool:
        """复位同步器的样子：D 接死 1，或者直接接在这样一只触发器后面。"""
        for _ in range(4):
            if "E" in self.cells[n]["connections"]:
                return False
            d = self.pin(n, "D")
            if d == "1":
                return True
            if self.driver.get(d) not in self.flops:
                return False
            n = self.driver[d]
        return False

    def chain(self, n: str) -> list[str]:
        """从第一级 n 开始，“输出只接到同时钟的下一只触发器的 D”能连多长。"""
        out = [n]
        while True:
            q = self.q[out[-1]]
            ld = self.loads.get(q, [])
            if q in self.out_port or len(ld) != 1 or ld[0][1] != "D" or self.dom.get(ld[0][0]) != self.dom[n] or ld[0][0] in out:
                return out
            out.append(ld[0][0])


def check(net: Net) -> tuple[list[tuple], list[str]]:
    """→（每一处：（类别，从，到，说明）），以及不用处理的事实。"""
    group = lambda srcs: "、".join(sorted({star(net.name[s]) for s in srcs}))
    cross, facts, first, ends = defaultdict(set), [], defaultdict(set), {}
    resets, rdc = defaultdict(set), defaultdict(set)
    for n, c in net.flops.items():
        for port, bits in c["connections"].items():
            if c["port_directions"][port] != "input" or port == ("C" if "C" in c["connections"] else "E"):
                continue
            srcs, logic = net.cone(bits[0])
            if port in ("R", "S") and net.is_async(n):
                loose = [s for s in srcs if s.startswith("@") or net.dom[s] != net.dom[n]]
                kind = "已同步" if not loose else "复位同步器" if net.walks_one(n) else "没有同步"
                resets[(net.dom[n], kind, "、".join(sorted({star(net.name.get(s, s[1:])) for s in srcs})))].add(n)
                continue
            for s in srcs:
                if s in net.dom and net.dom[s] == net.dom[n]:
                    if net.wipers(s) - net.wipers(n):
                        rdc[(star(net.name[s]), star(net.name[n]), "、".join(sorted(net.wipers(s) - net.wipers(n))))].add(n)
                elif s in net.dom:
                    ch = net.chain(n)
                    enable = net.cone(net.pin(n, "E"))[0] if "E" in c["connections"] else frozenset()
                    if port == "D" and len(ch) > 1:
                        cls = "同步器前面有逻辑" if logic else "已同步"
                        first[s].add(n)
                        ends.setdefault(ch[-1], set()).add(s)
                    elif port == "D" and not logic and enable and all(net.dom.get(e, net.dom[n]) == net.dom[n] for e in enable):
                        cls = "使能采样"
                    else:
                        cls = "只有一级" if port == "D" and not logic else "未同步"
                    cross[(net.dom[s], net.dom[n], cls, star(net.name[n]), len(ch))].add(s)

    out = []
    for (a, b, cls, dst, stages), srcs in sorted(cross.items(), key=lambda kv: (kv[0][0], kv[0][1], ORDER.index(kv[0][2]), kv[0][3])):
        note = f"{a} → {b}" + (f"，{stages} 级" if cls == "已同步" else "")
        out.append((cls, group(srcs), dst, note + (f"；{len(srcs)} 位各走各的，必须保证一次只变一位" if cls == "已同步" and len(srcs) > 1 else "")))
    for s, stages in sorted(first.items(), key=lambda kv: net.name[kv[0]]):
        if len(stages) > 1:
            out.append(("同步了不止一次", star(net.name[s]), group(stages), "几份结果可能差一拍"))
    # 汇聚：同一处逻辑里，用到了两个以上各自同步过来的信号
    meet = defaultdict(set)
    sinks = [(star(net.name[n]), net.pin(n, p)) for n, c in net.flops.items() for p in ("D", "E") if p in c["connections"]] + [(star(p), b) for b, p in net.out_port.items()]
    for where, bit in sinks:
        got = [e for e in net.cone(bit)[0] if e in ends]
        if len(got) > 1 and len({star(net.name[s]) for e in got for s in ends[e]}) > 1:
            meet[group(got)].add(where)
    for names, where in sorted(meet.items()):
        out.append(("汇聚", names, "、".join(sorted(where)), "分别同步过来，到这里又合在一起"))
    for (a, b, who), k in sorted(rdc.items()):
        out.append(("复位域", a, b, f"{a} 会被 {who} 随时清掉，{b} 不受它管"))
    for (d, kind, who), k in sorted(resets.items()):
        if kind == "没有同步":
            out.append(("复位没有同步", who, f"{d} 域", f"{len(k)} 只触发器的异步复位，松开的时刻和 {d} 无关"))
        else:
            facts.append(f"{d} 域：{len(k)} 只触发器" + (f"组成 {who} 的复位同步器" if kind == "复位同步器" else f"的异步复位来自本域的 {who}"))
    by_port = defaultdict(set)
    for b, p in net.out_port.items():
        by_port[p] |= {s for s in net.cone(b)[0] if s in net.flops}
    for p, srcs in sorted(by_port.items()):
        if len({net.dom[s] for s in srcs}) > 1:
            out.append(("输出混了两个域", group(srcs), p, "、".join(sorted({net.dom[s] for s in srcs}))))
    return out, facts


def main(argv: list[str]) -> int:
    def opt(name: str) -> str:
        return argv[argv.index(name) + 1] if name in argv else ""
    if not argv or not argv[0].endswith(".json"):
        print(__doc__)
        return 2
    net = Net(argv[0], opt("--top"), [p for p in opt("--async").split(",") if p])
    found, facts = check(net)
    waive = {}
    if opt("--waive") and Path(opt("--waive")).exists():
        for line in Path(opt("--waive")).read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                cls, path, why = (x.strip() for x in line.split("|", 2))
                waive[(cls, *(x.strip() for x in path.split("→")))] = why
    clocks = sorted({net.dom[n] for n in net.flops})
    print(f"{opt('--top')}：触发器 {len(net.flops)} 只，时钟 {len(clocks)} 个（{'、'.join(clocks)}）")
    good = todo = said = 0
    for cls, a, b, note in found:
        why = waive.pop((cls, a, b), None) or waive.get((cls, "*", "*"))
        print(f"  {'  ' if cls == '已同步' or why else '✗ '}{pad(cls, 18)}{a} → {b}（{note}）")
        if why:
            print(f"      理由：{why}")
        good, said, todo = good + (cls == "已同步"), said + bool(why), todo + (cls != "已同步" and not why)
    if not found:
        print("    没有跨时钟域的路径")
    for f in facts:
        print(f"    {f}")
    for cls, a, b in waive:
        if a != "*":
            print(f"  ✗ 理由过期了：{cls} | {a} → {b}：设计里已经没有这一处")
            todo += 1
    print(f"小结：{good} 处已同步，{said} 处有理由，{todo} 处要处理")
    return 1 if todo and "--strict" in argv else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""cdccheck —— 跨时钟域的结构检查：在 Yosys 综合出的网表里，找出每一处“数据从一个时钟的触发器走到另一个时钟的触发器”的地方，
并看它是不是按规矩过了同步器。

用法：python3 tools/cdccheck.py NETLIST.json --top NAME [--strict]
    --strict     有“要处理或者要说明理由”的地方时，退出码为 1
    NETLIST.json 由 Yosys 写出（labs/c20_cdc/Makefile 的 make cdc-NAME）：
        read_verilog -sv …; hierarchy -top NAME; proc; flatten; setattr -set keep 1 t:$dff t:$adff t:$dffsr;
        synth -top NAME; write_json NETLIST.json
    （给触发器加 keep，是为了不让综合把两只“看上去一样”的触发器合并成一只）

它只看结构，把每一处分成这几类：
    已同步                  源触发器的输出直接接到一只触发器，这只触发器的输出又只接到同一个时钟的另一只触发器（两级同步器）
    使能采样                数据直接接到另一个时钟的触发器，什么时候采由那边的使能决定：要另外说明“使能有效时数据已经稳定”
    只有一级                直接接到了另一个时钟的触发器，但那只触发器的输出马上就被别的逻辑用了
    同步器前面有组合逻辑    后面是两级同步器，但进同步器之前经过了门：门的输出会有毛刺
    未同步                  经过组合逻辑进了另一个时钟的触发器
另外报告：同一个信号被同步了不止一次；一组信号是一位一位分别同步的；输出端口同时取决于两个时钟域；
异步复位是来自本时钟域的触发器（同步撤销），还是直接来自输入端口。

这是教学用的小工具，只认识触发器之间的结构；真正的 CDC 检查工具还要认握手协议、FIFO、时钟门控等许多模式。
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

FLOP = re.compile(r"^\$_(S?DFF(E|CE|SR|SRE)?|DLATCH(SR)?)_")
ASYNC = re.compile(r"^\$_(DFF(E|SR|SRE)?|DLATCH(SR)?)_")       # 这些类型上的 R / S 引脚是异步的
ORDER = ["未同步", "只有一级", "同步器前面有组合逻辑", "使能采样", "已同步"]


def opt(argv: list[str], name: str, default: str = "") -> str:
    return argv[argv.index(name) + 1] if name in argv else default


def star(name: str) -> str:
    """wgray[3] → wgray[*]；g_w2r[2].u.m → g_w2r[*].u.m：同一组的各位归到一起。"""
    return re.sub(r"\[\d+\]", "[*]", name)


def pad(s: str, width: int) -> str:
    """按显示宽度补空格（一个汉字占两格）。"""
    w = sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in s)
    return s + " " * max(0, width - w)


def main(argv: list[str]) -> int:
    files = [a for a in argv if a.endswith(".json")]
    if not files:
        print(__doc__)
        return 2
    data = json.loads(Path(files[0]).read_text())
    top = opt(argv, "--top") or next(iter(data["modules"]))
    mod = data["modules"][top]
    cells = mod["cells"]

    # ── 每一位线的名字：优先用 RTL 里有的名字，其中挑最短的 ──
    name_of: dict[int, tuple] = {}
    for name, net in mod["netnames"].items():
        hidden = bool(net.get("hide_name", 0)) or name.startswith("$")
        off = int(net.get("offset", 0))
        for k, b in enumerate(net["bits"]):
            if not isinstance(b, int):
                continue
            label = f"{name}[{k + off}]" if len(net["bits"]) > 1 else name
            key = (hidden, len(label), label)
            if b not in name_of or key < name_of[b]:
                name_of[b] = key

    def nm(b) -> str:
        return name_of[b][2] if b in name_of else f"n{b}"

    driver: dict[int, str] = {}
    loads: dict[int, list[tuple[str, str]]] = defaultdict(list)
    for cname, c in cells.items():
        for port, bits in c["connections"].items():
            for b in bits:
                if not isinstance(b, int):
                    continue
                if c["port_directions"][port] == "output":
                    driver[b] = cname
                else:
                    loads[b].append((cname, port))
    in_port = {b: p for p, d in mod["ports"].items() if d["direction"] == "input" for b in d["bits"] if isinstance(b, int)}
    out_port = {b: p for p, d in mod["ports"].items() if d["direction"] == "output" for b in d["bits"] if isinstance(b, int)}

    flops = {n: c for n, c in cells.items() if FLOP.match(c["type"])}

    def clk_pin(c) -> str:
        return "C" if "C" in c["connections"] else "E"

    dom = {n: nm(c["connections"][clk_pin(c)][0]) for n, c in flops.items()}
    q_bit = {n: c["connections"]["Q"][0] for n, c in flops.items()}
    ff_name = {n: nm(q_bit[n]) for n in flops}

    memo: dict[int, tuple[frozenset, frozenset, bool]] = {}

    def cone(bit) -> tuple[frozenset, frozenset, bool]:
        """这一位往回追到触发器或输入端口：（源触发器，源端口，中间有没有组合逻辑）。"""
        if not isinstance(bit, int):
            return frozenset(), frozenset(), False
        if bit in memo:
            return memo[bit]
        memo[bit] = (frozenset(), frozenset(), False)                      # 防环
        if bit in in_port:
            r = (frozenset(), frozenset([in_port[bit]]), False)
        elif bit not in driver:
            r = (frozenset(), frozenset(), False)
        elif driver[bit] in flops:
            r = (frozenset([driver[bit]]), frozenset(), False)
        else:
            c = cells[driver[bit]]
            ffs, ports = set(), set()
            for port, bits in c["connections"].items():
                if c["port_directions"][port] == "input":
                    for b in bits:
                        f, p, _ = cone(b)
                        ffs |= f
                        ports |= p
            r = (frozenset(ffs), frozenset(ports), True)
        memo[bit] = r
        return r

    def second_stage(n: str) -> bool:
        """触发器 n 的输出是不是只接到同一个时钟的另一只触发器的 D 上。"""
        q = q_bit[n]
        ld = loads.get(q, [])
        return q not in out_port and len(ld) == 1 and ld[0][0] in flops and ld[0][1] == "D" and dom[ld[0][0]] == dom[n]

    def names(ffs) -> str:
        groups: dict[str, int] = defaultdict(int)
        for f in ffs:
            groups[star(ff_name[f])] += 1
        return "、".join(f"{g}（{k} 位）" for g, k in sorted(groups.items()))

    found: dict[tuple, set] = defaultdict(set)         # (源时钟, 目的时钟, 类别, 目的) → 源触发器
    first_stages: dict[str, set] = defaultdict(set)
    resets: dict[tuple, int] = defaultdict(int)
    for n, c in flops.items():
        is_async = bool(ASYNC.match(c["type"]))
        conn = c["connections"]
        for port, bits in conn.items():
            if c["port_directions"][port] != "input" or port == clk_pin(c):
                continue
            ffs, ports, logic = cone(bits[0])
            if port in ("R", "S") and is_async:
                d = conn["D"][0]
                chain = d == "1" or (isinstance(d, int) and driver.get(d) in flops and cells[driver[d]]["connections"]["D"][0] == "1")
                if ffs and all(dom[f] == dom[n] for f in ffs) and not ports:
                    resets[(dom[n], 0, f"复位来自本时钟域的触发器 {names(ffs)}：撤销和时钟对齐")] += 1
                elif chain and ports and not ffs:
                    resets[(dom[n], 1, f"这是复位同步器本身（数据端接常数 1），复位直接来自 {'、'.join(sorted(ports))}")] += 1
                else:
                    src = "、".join(sorted(ports) + [f"{dom[f]} 域的 {star(ff_name[f])}" for f in sorted(ffs) if dom[f] != dom[n]])
                    resets[(dom[n], 2, f"复位直接来自 {src or '组合逻辑'}：什么时候撤销和 {dom[n]} 无关")] += 1
                continue
            for f in ffs:
                if dom[f] == dom[n]:
                    continue
                direct = not logic and port == "D"
                if direct and second_stage(n):
                    cls = "已同步"
                    first_stages[f].add(n)
                elif direct and "E" in conn and all(dom[g] == dom[n] for g in cone(conn["E"][0])[0]):
                    cls = "使能采样"
                elif direct:
                    cls = "只有一级"
                elif port == "D" and second_stage(n):
                    cls = "同步器前面有组合逻辑"
                else:
                    cls = "未同步"
                found[(dom[f], dom[n], cls, star(ff_name[n]))].add(f)

    clocks = sorted(set(dom.values()))
    print(f"跨时钟域检查：{top}，触发器 {len(flops)} 只，时钟 {len(clocks)} 个（{'、'.join(clocks)}）")
    good = todo = 0
    last = None
    for (s, d, cls, dst), srcs in sorted(found.items(), key=lambda kv: (kv[0][0], kv[0][1], ORDER.index(kv[0][2]), kv[0][3])):
        if (s, d) != last:
            print(f"{s} → {d}")
            last = (s, d)
        print(f"  {pad(cls, 20)}  {names(srcs)} → {dst}")
        if cls == "已同步":
            good += 1
            if len(srcs) > 1:
                print(f"  {pad('', 20)}  提醒：这 {len(srcs)} 位是一位一位分别同步的，必须保证一次只变一位（比如 Gray 码）")
        else:
            todo += 1
    for f, stages in sorted(first_stages.items(), key=lambda kv: ff_name[kv[0]]):
        if len(stages) > 1:
            print(f"  {pad('同步了不止一次', 20)}  {ff_name[f]} → {'、'.join(sorted(star(ff_name[n]) for n in stages))}：几份结果可能差一拍")
            todo += 1
    if not found:
        print("  没有从一个时钟的触发器到另一个时钟的触发器的路径")
    by_port: dict[str, set] = defaultdict(set)         # 输出端口：同时取决于两个时钟域的触发器
    for b, pname in out_port.items():
        by_port[pname] |= cone(b)[0]
    for pname, ffs in sorted(by_port.items()):
        doms = sorted({dom[f] for f in ffs})
        if len(doms) > 1:
            parts = "；".join(f"{d} 域的 {names([f for f in ffs if dom[f] == d])}" for d in doms)
            print(f"输出端口 {pname} 同时取决于两个时钟域的触发器：{parts}")
            todo += 1
    for (d, kind, text), k in sorted(resets.items()):
        print(f"异步复位（{d} 域，{k} 只触发器）：{text}")
        todo += kind == 2
    print(f"小结：{good} 处已同步，{todo} 处要处理或者要说明理由")
    return 1 if todo and "--strict" in argv else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

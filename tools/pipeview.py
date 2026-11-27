#!/usr/bin/env python3
"""pipeview —— 流水线时空图：从仿真的逐拍记录里还原“每条指令在每一拍走到了哪一级”。

用法：python3 tools/pipeview.py build/sum.pipe build/sum.hex [--from 1] [--to 20] [--json]
记录由 cpu/tb/tb_cpu.sv 在 -DPIPEVIEW 时写出（make pipe-名字 CORE=rv32_pipe），每拍一行：
    拍号  IF的pc 有效  ID的pc 有效  EX的pc 有效  MEM的pc 有效  WB的pc 有效  停顿 冲刷 改向 转发标志(4 位)

横轴是时钟周期，每条指令一行。记号：
    IF ID EX MEM WB   指令这一拍所在的级；同一级连着出现两次 = 它在那里等了一拍（停顿）
    EX<M  EX<W        这一拍在 EX 级用了转发来的值：来自 MEM 级 / WB 级里那条更早的指令
    xx                指令被作废（冲刷；带陷入的核里还有：陷入、mret、被中断顶掉）
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rvsim  # noqa: E402

STAGES = ["IF", "ID", "EX", "MEM", "WB"]


def analyse(text: str, words: list[int]) -> dict:
    """Return {"cycles": n, "rows": [{pc, text, first, stages: {cycle: stage}, killed: cycle|None, fwd: [[cycle, operand, from_stage, from_row]]}],
    "stalls": [cycles], "kills": [cycles], "redirects": [cycles]}. Raises ValueError if the log contradicts the movement rules."""
    rows: list[dict] = []
    slot: dict[str, int | None] = dict.fromkeys(STAGES)       # stage -> row index
    stalls, kills, redirects, traps = [], [], [], []
    last = 0
    fetch_new = True
    for line in text.split("\n"):
        p = line.split()
        if len(p) not in (15, 16):
            continue
        t = int(p[0])
        last = t
        pcs = {s: int(p[1 + 2 * k], 16) for k, s in enumerate(STAGES)}
        valid = {s: p[2 + 2 * k] == "1" for k, s in enumerate(STAGES)}
        stall, kill, redirect = p[11] == "1", p[12] == "1", p[13] == "1"
        fwd = p[14]
        flush_all, take_irq = (p[15][0] == "1", p[15][1] == "1") if len(p) == 16 else (False, False)
        if fetch_new or slot["IF"] is None:
            slot["IF"] = None
            if valid["IF"]:
                pc = pcs["IF"]
                insn = words[pc >> 2] if pc >> 2 < len(words) else 0
                rows.append({"pc": pc, "text": rvsim.disasm(insn, pc), "first": t, "stages": {}, "killed": None, "fwd": []})
                slot["IF"] = len(rows) - 1
        for s in STAGES:
            r = slot[s]
            if (r is not None) != valid[s] or (r is not None and rows[r]["pc"] != pcs[s]):
                raise ValueError(f"第 {t} 拍 {s} 级：记录是 pc={pcs[s]:08x} 有效={int(valid[s])}，按移动规则推出的是 "
                                 + ("空" if r is None else f"pc={rows[r]['pc']:08x}"))
            if r is not None:
                rows[r]["stages"][t] = s
        ex = slot["EX"]
        if ex is not None:
            for k, (operand, src) in enumerate(((1, "MEM"), (1, "WB"), (2, "MEM"), (2, "WB"))):
                if fwd[k] == "1" and slot[src] is not None:
                    rows[ex]["fwd"].append([t, operand, src, slot[src]])
        # how everything moves at the clock edge that ends this cycle
        nxt = {"WB": slot["MEM"], "MEM": slot["EX"]}
        if flush_all:                   # a trap or mret in MEM: the three younger instructions go, and so does an interrupted one
            traps.append(t)
            for st in ("IF", "ID", "EX") + (("MEM",) if take_irq else ()):
                if slot[st] is not None:
                    rows[slot[st]]["killed"] = t
            nxt.update(WB=None if take_irq else slot["MEM"], MEM=None, EX=None, ID=None, IF=None)
            fetch_new = True
        elif kill:
            kills.append(t)
            for s in ("IF", "ID"):
                if slot[s] is not None:
                    rows[slot[s]]["killed"] = t
            nxt.update(EX=None, ID=None, IF=None)
            fetch_new = True
        elif stall:
            stalls.append(t)
            nxt.update(EX=None, ID=slot["ID"], IF=slot["IF"])
            fetch_new = False
        else:
            nxt.update(EX=slot["ID"], ID=slot["IF"], IF=None)
            fetch_new = True
        slot = nxt
        if redirect:
            redirects.append(t)
    return {"cycles": last, "rows": rows, "stalls": stalls, "kills": kills, "redirects": redirects, "traps": traps}


def text_view(d: dict, t0: int, t1: int) -> str:
    t1 = min(t1, d["cycles"])
    rows = [r for r in d["rows"] if any(t0 <= t <= t1 for t in r["stages"]) or (r["killed"] is not None and t0 <= r["killed"] + 1 <= t1)]
    wl = max([len(r["text"]) for r in rows] + [8])
    out = ["周期" + " " * (wl + 3) + "".join(f"{t:<6d}" for t in range(t0, t1 + 1))]
    for r in rows:
        cells = []
        for t in range(t0, t1 + 1):
            s = r["stages"].get(t, "")
            if s == "EX" and any(f[0] == t for f in r["fwd"]):
                s += "<" + "".join(sorted({f[2][0] for f in r["fwd"] if f[0] == t}))
            if not s and r["killed"] is not None and t == r["killed"] + 1:
                s = "xx"
            cells.append(f"{s:<6}")
        out.append(f"{r['pc']:04x}  {r['text']:<{wl}}" + "".join(cells).rstrip().join([" ", ""]))
    return "\n".join(line.rstrip() for line in out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="流水线时空图")
    ap.add_argument("pipe")
    ap.add_argument("hex")
    ap.add_argument("--from", dest="t0", type=int, default=1)
    ap.add_argument("--to", dest="t1", type=int, default=0)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    words = [int(t, 16) for t in Path(a.hex).read_text().split()]
    try:
        d = analyse(Path(a.pipe).read_text(), words)
    except ValueError as exc:
        print(f"pipeview：{exc}")
        return 1
    if a.json:
        print(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
        return 0
    t1 = a.t1 or min(d["cycles"], a.t0 + 13)
    print(text_view(d, a.t0, t1))
    n = sum(1 for r in d["rows"] if "WB" in r["stages"].values())
    print(f"共 {d['cycles']} 个周期，{n} 条指令走完；停顿 {len(d['stalls'])} 次，冲刷 {len(d['kills'])} 次"
          + (f"，陷入或返回 {len(d['traps'])} 次" if d["traps"] else "") + f"（共作废 {sum(1 for r in d['rows'] if r['killed'] is not None)} 条）")
    return 0


if __name__ == "__main__":
    sys.exit(main())

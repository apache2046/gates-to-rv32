#!/usr/bin/env python3
"""pipeview —— 流水线时空图：从仿真的逐周期记录里还原“每条指令在每个周期走到了哪一段、用了谁的结果”。

用法：python3 tools/pipeview.py build/sum.pipe build/sum.hex [--from 1] [--to 20] [--ops] [--json]
记录由 cpu/pipe/pipeview.sv 写出（make pipe-名字），每个周期一行，格式见那个文件的开头。

横轴是时钟周期，每条指令一行。记号：
    IF ID EX MEM WB   指令这个周期所在的段；同一段连着出现两次 = 它在那里等了一个周期（stall）
    EX<M  EX<W        这个周期在 EX 段用了 forwarding 来的值：来自 MEM 段 / WB 段里那条更早的指令
    EX!               这个周期在 EX 段用的操作数不是该用的那个值（--ops 会写出用了多少、应当是多少）
    xx                指令被作废（flush）
行尾的 “← 不该执行”：它是顺着错误的方向取进来的，却没有被作废。

连线的时候会核对：记录和流水线的移动规则对不上，就报错，而不是画一张错的图。
作为模块：analyse(记录, 机器码列表) 返回一个字典，见它的说明。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rvsim  # noqa: E402

STAGES = ["IF", "ID", "EX", "MEM", "WB"]
READS = {"R": (1, 2), "S": (1, 2), "B": (1, 2), "I": (1,), "SH": (1,), "L": (1,), "CSR": (1,)}      # 每种格式读第几个源寄存器


def parse(line: str) -> dict | None:
    """“周期 IF 有效 pc ID … ” → {"t": 周期, "IF": [有效, pc], "ID": […], …}；不完整的行返回 None。"""
    p = line.split()
    if not p or not p[0].isdigit() or "FW" not in p:
        return None
    out, key = {"t": int(p[0])}, None
    for word in p[1:]:
        if word.isupper() and word.isalpha():
            key = word
            out[key] = []
        else:
            out[key].append(word)
    return out if len(out["FW"]) == 1 else None


def analyse(text: str, words: list[int], base: int = 0) -> dict:
    """返回 {cycles, slots, rows, stalls, kills, redirects, traps, regs}。stalls 等四项是周期号的列表；slots 是一次改向作废几条；
    regs 是走完之后 {寄存器号: 值}。
    rows 的每一项是一条取进来的指令，按取指的先后：
        pc insn text   stages {周期: 段}   killed 在哪个周期被作废（没有就是 None）   shadow 不该执行却没被作废
        rd wb          写回的寄存器和值（没走到 WB 就是 0、None）
        ops            EX 段用到的操作数：{t 周期, k 第几个, reg, val 用的值, from 来自哪里, row 生产者是第几行, want 应当是多少, ok}
                       from：MEM、WB 是 forwarding；BYP 是寄存器堆同一个周期先写后读；RF 是正常从寄存器堆读"""
    rows: list[dict] = []
    slot: dict[str, int | None] = dict.fromkeys(STAGES)       # 段 → 第几行
    stalls, kills, redirects, traps = [], [], [], []
    last, fetch_new, slots, seen = 0, True, 2, {}
    for line in text.split("\n"):
        c = parse(line)
        if c is None:
            continue
        t = last = c["t"]
        valid = {s: c[s][0] == "1" for s in STAGES}
        if fetch_new or slot["IF"] is None:
            slot["IF"] = None
            if valid["IF"]:
                pc = int(c["IF"][1], 16)
                k = (pc - base) >> 2
                insn = words[k] if 0 <= k < len(words) else 0
                name = rvsim.disasm(insn, pc) if insn & 3 == 3 else f".word 0x{insn:08x}"         # 最低两位不是 11：不是 32 位指令，是数据
                rows.append({"pc": pc, "insn": insn, "text": name, "stages": {}, "killed": None, "shadow": False, "rd": 0, "wb": None, "ops": []})
                slot["IF"] = len(rows) - 1
        for s in STAGES:
            r = slot[s]
            if (r is not None) != valid[s] or (r is not None and rows[r]["pc"] != int(c[s][1], 16)):
                raise ValueError(f"第 {t} 个周期 {s} 段：记录是 pc={c[s][1]} 有效={int(valid[s])}，按移动规则推出的是 " + ("空" if r is None else f"pc={rows[r]['pc']:08x}"))
            if r is not None:
                rows[r]["stages"][t] = s
        seen[t] = c
        if slot["WB"] is not None:
            rows[slot["WB"]]["rd"], rows[slot["WB"]]["wb"] = int(c["WB"][2], 16), c["WB"][3]
        elif slot["MEM"] is not None:                          # 仿真在它走到 WB 之前就结束了：先记下它要写回的值
            rows[slot["MEM"]].setdefault("late", c["MEM"][3])

        # 时钟沿到来时，每条指令往哪里走
        stall, kill, redirect = c["HZ"][0] == "1", c["HZ"][1], c["HZ"][2] == "1"
        flush_all, take_irq = (x == "1" for x in c["TR"][0]) if "TR" in c else (False, False)
        nxt: dict[str, int | None] = {"WB": slot["MEM"], "MEM": slot["EX"]}
        dead: tuple[str, ...] = ()
        if flush_all:                                          # MEM 段进 trap 或 mret：后面三条全部作废；被中断顶掉的那条也是
            traps.append(t)
            dead = ("IF", "ID", "EX") + (("MEM",) if take_irq else ())
            nxt = {"WB": None if take_irq else slot["MEM"], "MEM": None, "EX": None, "ID": None, "IF": None}
            fetch_new = True
        elif "1" in kill:                                      # kill 是一位：IF、ID 都作废；是两位（分支提前判定的那颗核）：IF、ID 各一位
            kills.append(t)
            dead = tuple(s for s, bit in zip(("IF", "ID"), kill if len(kill) == 2 else kill * 2) if bit == "1")
            slots = 3 - len(kill)
            nxt.update(EX=None if "ID" in dead else slot["ID"], ID=None, IF=None)
            fetch_new = True
        elif stall:
            stalls.append(t)
            nxt.update(EX=None, ID=slot["ID"], IF=slot["IF"])
            fetch_new = False
        else:
            nxt.update(EX=slot["ID"], ID=slot["IF"], IF=None)
            fetch_new = True
        for s in dead:
            if slot[s] is not None:
                rows[slot[s]]["killed"] = t
        if redirect:
            redirects.append(t)
            for s in ("IF", "ID"):
                if slot[s] is not None and s not in dead and not (len(kill) == 2 and s == "ID"):
                    rows[slot[s]]["shadow"] = True
        slot = nxt

    regs = {}
    for r in rows:
        if r["rd"] and r["wb"] is not None and "WB" in r["stages"].values():
            regs[r["rd"]] = r["wb"]
    _operands(rows, seen)
    return {"cycles": last, "slots": slots, "rows": rows, "stalls": stalls, "kills": kills, "redirects": redirects, "traps": traps, "regs": regs}


def _operands(rows: list[dict], seen: dict[int, dict]) -> None:
    """每条指令在 EX 段用的操作数来自哪里、对不对。“应当是多少”：按取指的先后往前找，最近一条写这个寄存器的指令写回了什么。"""
    last: dict[int, int] = {}                                  # 寄存器 → 最近是第几行写的
    for n, r in enumerate(rows):
        makers = dict(last)
        if _writes(r):
            last[_writes(r)] = n
        ex = [t for t, s in r["stages"].items() if s == "EX"]
        insn = rvsim.decode(r["insn"])
        if not ex or insn is None:
            continue
        t = ex[-1]
        for k in READS.get(rvsim.INSNS[insn.name][0], ()):
            reg = insn.rs1 if k == 1 else insn.rs2
            if reg == 0:
                continue
            maker = makers.get(reg)
            val, flags = seen[t]["EX"][1 + k], seen[t]["FW"][0][2 * k - 2:2 * k]
            src = "MEM" if flags[0] == "1" else "WB" if flags[1] == "1" else "RF"
            want = val
            if maker is not None:
                m = rows[maker]
                want = m["wb"] if m["wb"] is not None else m.get("late", val)
                if src == "RF" and val == want and any(s == "WB" and u == t - 1 for u, s in m["stages"].items()):
                    src = "BYP"
            r["ops"].append({"t": t, "k": k, "reg": reg, "val": val, "from": src, "row": maker, "want": want, "ok": val == want})


def _writes(r: dict) -> int:
    """这一行（没有被作废的话）写哪个寄存器；不写就是 0。"""
    insn = rvsim.decode(r["insn"])
    if r["killed"] is not None or insn is None or rvsim.INSNS[insn.name][0] in ("S", "B", "FENCE") or insn.name in ("ecall", "ebreak", "mret", "wfi"):
        return 0
    return insn.rd if "MEM" in r["stages"].values() or "WB" in r["stages"].values() else 0


def cell(r: dict, t: int) -> str:
    """这一行在第 t 个周期的格子里写什么。"""
    s = r["stages"].get(t, "")
    if s == "EX":
        if any(not o["ok"] for o in r["ops"] if o["t"] == t):
            return "EX!"
        return s + ("<" + "".join(sorted({o["from"][0] for o in r["ops"] if o["t"] == t and o["from"] in ("MEM", "WB")}))).rstrip("<")
    return s or ("xx" if r["killed"] is not None and t == r["killed"] + 1 else "")


def text_view(d: dict, t0: int, t1: int) -> str:
    t1 = min(t1, d["cycles"])
    rows = [r for r in d["rows"] if any(t0 <= t <= t1 for t in r["stages"]) or (r["killed"] is not None and t0 <= r["killed"] + 1 <= t1)]
    wl = max([len(r["text"]) for r in rows] + [8])
    out = ["周期" + " " * (wl + 3) + "".join(f"{t:<6d}" for t in range(t0, t1 + 1))]
    for r in rows:
        line = f"{r['pc']:04x}  {r['text']:<{wl}} " + "".join(f"{cell(r, t):<6}" for t in range(t0, t1 + 1))
        out.append(line.rstrip() + ("  ← 不该执行" if r["shadow"] and "EX" in r["stages"].values() else ""))
    return "\n".join(line.rstrip() for line in out)


def ops_view(d: dict, t0: int, t1: int) -> list[str]:
    where = {"MEM": "MEM 段", "WB": "WB 段", "BYP": "寄存器堆（同一个周期刚写进去）", "RF": "寄存器堆"}
    out = []
    for r in d["rows"]:
        for o in r["ops"]:
            if t0 <= o["t"] <= t1:
                out.append(f"第 {o['t']:>2} 个周期  {r['text']:<20} {rvsim.ABI[o['reg']]:<4} = {o['val']}，来自{where[o['from']]}" + ("" if o["ok"] else f"　✗ 应当是 {o['want']}"))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pipe")
    ap.add_argument("hex")
    ap.add_argument("--from", dest="t0", type=int, default=1)
    ap.add_argument("--to", dest="t1", type=int, default=0)
    ap.add_argument("--ops", action="store_true", help="再列出 EX 段用到的每个操作数")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    words = rvsim.read_hex(a.hex)
    text = Path(a.pipe).read_text(encoding="utf-8")
    first = next((c for c in map(parse, text.split("\n")) if c), None)
    if first is None:
        print(f"pipeview：{a.pipe} 里没有记录")
        return 1
    try:
        d = analyse(text, words, 0x8000_0000 if int(first["IF"][1], 16) >= 0x8000_0000 else 0)
    except ValueError as exc:
        print(f"pipeview：{exc}")
        return 1
    if a.json:
        print(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
        return 0
    t1 = a.t1 or min(d["cycles"], a.t0 + 13)
    print(text_view(d, a.t0, t1))
    if a.ops:
        print("\n".join(ops_view(d, a.t0, t1)))
    n = sum(1 for r in d["rows"] if "WB" in r["stages"].values())
    dead, wrong, extra = (sum(1 for r in d["rows"] if f(r)) for f in (lambda r: r["killed"] is not None, lambda r: any(not o["ok"] for o in r["ops"]),
                                                                    lambda r: r["shadow"] and "WB" in r["stages"].values()))
    print(f"共 {d['cycles']} 个周期，{n} 条指令走完；stall {len(d['stalls'])} 次，改向 {len(d['redirects'])} 次" + (f"，进出 trap {len(d['traps'])} 次" if d["traps"] else "")
          + f"，作废 {dead} 条" + (f"；{wrong} 条用错了操作数" if wrong else "") + (f"；{extra} 条不该执行" if extra else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())

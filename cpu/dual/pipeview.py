#!/usr/bin/env python3
"""把 tb/pipelog.sv 记下的文件画成时空图或者发射表（make pipe-名字、make slots-名字 调用）。

用法：python3 pipeview.py build/sum.pipe [--from 周期] [--to 周期] [--slots] [--json]
时空图：横着是周期，每条指令占一行。记号和前面几章一样，多了两样：
    IF ID EX MEM WB   这个周期在哪一段。EX、MEM 连着出现几次，就是在那里停了几个周期
    ··                取到了，在取指队列里等着轮到自己进 ID 段
    xx                作废了
    ┌ └               行首：这两条是一起走的一对
发射表（--slots）：每个周期一行，离开 ID 段的是哪两条；空着的槽写明原因。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import rvsim  # noqa: E402

NAMES = {"f": "IF", "d": "ID", "x": "EX", "m": "MEM", "w": "WB"}
WHY = ["", "改了方向，新指令还在路上", "队列里的指令不够", "要等取数、乘法的结果", "除法没算完，或存储器没应答", "有一条必须单独走", "第二条要用第一条的结果",
       "两条都要访存", "两条都可能改方向", "两条都要乘除", "关掉了双发射"]         # 次序同 dual_types.sv 的 why_t


def load(path: str) -> list[dict]:
    """每条指令一个 dict，按取指的次序：seq pc insn text，f d x m w 是进入各段的周期（没到过是 0），dead 是作废的周期，
    trap 是它有没有引发异常，pair 是同伴的 seq（单独走的是 -1）。"""
    rows = []
    for line in Path(path).read_text(encoding="utf-8").split("\n"):
        p = line.split()
        if len(p) == 10:
            r = {"seq": int(p[0]), "pc": int(p[1], 16), "insn": int(p[2], 16), "pair": -1}
            r["text"] = rvsim.disasm(r["insn"], r["pc"]) if r["insn"] & 3 == 3 else f".word 0x{r['insn']:08x}"
            r.update(zip("f d x m w dead trap".split(), map(int, p[3:])))
            rows.append(r)
    rows.sort(key=lambda r: r["seq"])
    for a, b in zip(rows, rows[1:]):
        if a["d"] and a["d"] == b["d"]:
            a["pair"], b["pair"] = b["seq"], a["seq"]
    return rows


def reasons(path: str) -> dict[int, tuple[int, int]]:
    """周期 → 两个槽空着的原因（0 是装了指令）。"""
    lines = (t.split() for t in Path(path).read_text(encoding="utf-8").split("\n"))
    return {int(p[1]): (int(p[2]), int(p[3])) for p in lines if len(p) == 4 and p[0] == "C"}


def slots(rows: list[dict], why: dict[int, tuple[int, int]], t0: int, t1: int) -> str:
    """发射表：每个周期离开 ID 段的是哪两条。连着几个周期一条都没走、原因也相同，就合成一行。"""
    at: dict[int, list[str]] = {}
    for r in rows:
        if r["d"]:
            at.setdefault(r["d"], []).append(f"{r['pc'] & 0xffff:04x} {r['text']}")
    wide = max([len(x[0]) for t, x in at.items() if t0 <= t <= t1] + [8]) + 3
    out = [f"周期       {'0 号槽':<{wide - 3}}1 号槽"]
    t = t0
    while t <= t1:
        w, x = why.get(t, (0, 0)), at.get(t, [])
        end = t
        while not x and end < t1 and not at.get(end + 1) and why.get(end + 1) == w:
            end += 1
        when = f"{t:>3}" if end == t else f"{t:>3} – {end}"
        first = x[0] if x else f"—— {WHY[w[0]]}"
        second = x[1] if len(x) > 1 else f"—— {WHY[w[1]]}" if x else f"（{end - t + 1} 个周期）" if end > t else ""
        gap = wide - sum(2 if ord(c) > 0x2e80 else 1 for c in first)
        out.append(f"{when:<11}{first}{' ' * max(2, gap) if x else ''}{second}".rstrip())
        t = end + 1
    return "\n".join(out)


def cells(r: dict) -> dict[int, str]:
    """周期 → 格子里写什么。"""
    marks = [(r[k], NAMES[k]) for k in "fdxmw" if r[k]]
    end = r["dead"] or r["w"] or marks[-1][0]
    out = {}
    for k, (t, s) in enumerate(marks):
        until = marks[k + 1][0] if k + 1 < len(marks) else end + 1
        out.update({c: s if c == t or s in ("EX", "MEM") else "··" for c in range(t, until)})
    if r["dead"]:
        out[r["dead"] + 1] = "xx"
    return out


def view(rows: list[dict], t0: int, t1: int) -> str:
    shown = [(r, cells(r)) for r in rows]
    shown = [(r, c) for r, c in shown if any(t0 <= t <= t1 for t in c)]
    wide = max([len(r["text"]) for r, _ in shown] + [8])
    out = ["周期" + " " * (wide + 5) + "".join(f"{t:<4d}" for t in range(t0, t1 + 1))]
    for r, c in shown:
        mark = " " if r["pair"] < 0 else "┌" if r["pair"] > r["seq"] else "└"
        line = f"{r['pc'] & 0xffff:04x} {mark} {r['text']:<{wide}}  " + "".join(f"{c.get(t, ''):<4}" for t in range(t0, t1 + 1))
        out.append(line.rstrip() + ("   引发异常" if r["trap"] else ""))
    return "\n".join(x.rstrip() for x in out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("log")
    ap.add_argument("--from", dest="t0", type=int, default=1)
    ap.add_argument("--to", dest="t1", type=int, default=0)
    ap.add_argument("--slots", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rows = load(a.log)
    if not rows:
        print(f"{a.log} 里没有记录")
        return 1
    if a.json:
        print(json.dumps({"rows": rows, "why": reasons(a.log)}))
        return 0
    last = max(max(r["w"], r["dead"], r["f"]) for r in rows)
    if a.slots:
        why = reasons(a.log)
        print(slots(rows, why, a.t0, min(a.t1 or last, max(why))))
    else:
        print(view(rows, a.t0, min(a.t1 or a.t0 + 17, last)))
    done = [r for r in rows if r["w"]]
    pairs = sum(1 for r in done if r["pair"] > r["seq"])
    dead = len(rows) - len(done)
    print(f"共 {last} 个周期，{len(done)} 条指令走完，其中 {2 * pairs} 条是成对走的（{pairs} 对）" + (f"；作废 {dead} 条" if dead else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())

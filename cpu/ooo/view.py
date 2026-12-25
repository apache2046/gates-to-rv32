#!/usr/bin/env python3
"""把 tb/ooolog.sv 记下来的东西画成时空图，或者排成手算用的几张表。

用法：python3 view.py 记录.pipe [--from 5] [--to 40] [--rows 20] [--json]          时空图（make pipe-名字）
      python3 view.py --state 记录.state [--from 1] [--to 12] [--json]              每个周期的几张表（make state-名字）
--zero 21：把第 22 个周期叫作第 1 个，--from、--to 也跟着这样数。
图里的记号：F 取指  D 派遣  E 正在算  M 等存储器回信  C 结果上总线  R 提交  · 等操作数，或者在访存队列里等  - 算完了，等前面的提交  x 作废
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import rvsim  # noqa: E402

KEYS = ("seq", "pc", "insn", "f", "d", "x", "m", "c", "r", "dead", "trap")


def text(insn: int, pc: int) -> str:
    try:
        return rvsim.disasm(insn, pc)
    except Exception:                                    # 错路上取来的可能是数据
        return f".word 0x{insn:08x}"


def read_pipe(path: str) -> dict:
    rows, why = [], {}
    for t in Path(path).read_text(encoding="utf-8").split("\n"):
        p = t.split()
        if p[:1] == ["C"]:
            why[p[1]] = [int(p[2]), int(p[3])]
        elif len(p) == len(KEYS):
            r = {k: int(v, 16 if k in ("pc", "insn") else 10) for k, v in zip(KEYS, p)}
            rows.append({**r, "text": text(r["insn"], r["pc"])})
    rows.sort(key=lambda r: r["seq"])
    return {"rows": rows, "why": why}


def memory(r: dict) -> bool:
    return r["insn"] & 0x7F in (0x03, 0x23)


def cell(r: dict, t: int) -> str:
    """第 t 个周期，这条指令在做什么。"""
    end = r["dead"] or r["r"]
    if t < r["f"] or (end and t > end):
        return " "
    if t == r["dead"]:
        return "x"
    if t == r["r"]:
        return "R"
    if t == r["f"]:
        return "F"
    if not r["d"] or t < r["d"]:
        return "."                                       # 在取指队列里
    if t == r["d"]:
        return "D"
    if not r["x"] or t < r["x"]:
        return "·"
    if t == r["c"]:
        return "C"
    if r["c"] and t > r["c"]:
        return "-"
    if r["m"] > 0 and t >= r["m"]:
        return "M"
    return "E" if t == r["x"] or not memory(r) else "·"      # 访存：算地址只要一个周期，后面是在队列里等


def chart(d: dict, a) -> None:
    rows = [r for r in d["rows"] if r["d"] and (r["r"] or r["dead"]) >= a.first and r["d"] <= a.last][:a.rows]
    if not rows:
        print("这一段没有指令")
        return
    t0, t1 = max(a.first, min(r["f"] for r in rows)), min(a.last, max(r["r"] or r["dead"] for r in rows))
    w, no = max(len(r["text"]) for r in rows), [t - a.zero for t in range(t0, t1 + 1)]
    print(" " * (w + 8) + "".join(str(t // 10 % 10) if t > 0 and t % 10 == 0 else " " for t in no))
    print(" " * (w + 8) + "".join(str(t % 10) if t > 0 else " " for t in no))
    for r in rows:
        print(f"{r['pc'] & 0xffff:04x}  {r['text']:<{w}}  " + "".join(cell(r, t) for t in range(t0, t1 + 1)).rstrip() + ("   引发异常" if r["trap"] else ""))


def num(s: str) -> int:
    return int(s) if s.isdigit() else 0                 # 从来没有写过的格子是 x


def read_state(path: str) -> list[dict]:
    out: list[dict] = []
    for t in Path(path).read_text(encoding="utf-8").split("\n"):
        p = t.split()
        if not p:
            continue
        k, v = p[0], p[1:]
        if k == "@":
            out.append({"t": num(v[0]), "rob": [], "rat": {}, "rs": [], "lsq": [], "bus": [], "commit": 0, "flush": 0, "trap": 0, "disp": 0})
        elif k == "R":
            out[-1]["rob"].append({"id": num(v[0]), "pc": int(v[1], 16), "done": num(v[2]), "rd": num(v[3]), "val": v[4]})
        elif k == "T":
            out[-1]["rat"][num(v[0])] = num(v[1])
        elif k in "IM":
            out[-1]["rs"].append({"md": int(k == "M"), "slot": num(v[0]), "id": num(v[1]), "pc": int(v[2], 16), "a": [num(v[3]), num(v[4]), v[5]], "b": [num(v[6]), num(v[7]), v[8]]})
        elif k == "L":
            out[-1]["lsq"].append({"slot": num(v[0]), "id": num(v[1]), "pc": int(v[2], 16), "st": num(v[3]), "ak": num(v[4]), "addr": v[5], "sent": num(v[6]), "fin": num(v[7]),
                                   "a": [num(v[8]), num(v[9]), v[10]], "b": [num(v[11]), num(v[12]), v[13]]})
        elif k == "B":
            out[-1]["bus"].append({"bus": num(v[0]), "id": num(v[1]), "val": v[2]})
        elif k == "E":
            out[-1] |= dict(zip(("commit", "flush", "trap", "disp"), map(num, v)))
    return out


def number(h: str) -> str:
    if "x" in h or "z" in h:
        return "x"
    v = int(h, 16)
    v -= (v >> 31) << 32
    return str(v) if abs(v) < 100000 else f"0x{int(h, 16):x}"


def program(path: Path) -> dict[int, tuple[str, int]]:
    """十六进制文件（$readmemh 的格式）里的每个字：地址 → (反汇编, 机器码)。"""
    out, at = {}, 0
    for w in re.sub(r"//.*", "", path.read_text(encoding="utf-8")).split():
        if w.startswith("@"):
            at = 4 * int(w[1:], 16)
        else:
            out[at] = (text(int(w, 16), at), int(w, 16))
            at += 4
    return out


def uses(insn: int) -> tuple[bool, bool]:
    """要不要读 rs1、rs2。不读的那一格里是什么都不作数。"""
    op = insn & 0x7F
    return op not in (0x37, 0x17, 0x6F), op in (0x33, 0x23, 0x63)


def tables(states: list[dict], a, names: dict[int, tuple[str, int]]) -> None:
    """names：pc → (反汇编, 机器码)。"""
    def op(o, used=True):
        return "—" if not used else number(o[2]) if o[0] else f"等#{o[1]}"
    for s in states:
        if not a.first <= s["t"] <= a.last:
            continue
        print(f"── 第 {s['t'] - a.zero} 个周期开始时 ──")
        print("  重命名表  " + ("  ".join(f"{rvsim.ABI[r]}→#{i}" for r, i in s["rat"].items()) or "都在寄存器堆里"))
        for r in s["rs"]:
            what, insn = names.get(r["pc"], ("?", 0))
            print(f"  station   #{r['id']}  {what:<18} 操作数 {op(r['a'], uses(insn)[0])}，{op(r['b'], uses(insn)[1])}")
        for r in s["lsq"]:
            print(f"  访存队列  #{r['id']}  {names.get(r['pc'], ('?', 0))[0]:<18} " + (f"地址 0x{r['addr']}" if r["ak"] else f"基址 {op(r['a'])}") + (f"，值 {op(r['b'])}" if r["st"] else "，请求已发" if r["sent"] and not r["fin"] else ""))
        for r in s["rob"]:
            print(f"  ROB       #{r['id']}  {names.get(r['pc'], ('?', 0))[0]:<18} " + (f"{rvsim.ABI[r['rd']]} = {number(r['val'])}" if r["done"] and r["rd"] else "算完了" if r["done"] else f"{rvsim.ABI[r['rd']]} 还没有算完" if r["rd"] else "还没有算完"))
        for b in s["bus"]:
            print(f"  总线      #{b['id']} 的结果是 {number(b['val'])}")
        if s["commit"] or s["flush"]:
            print(f"  提交 {s['commit']} 条" + ("，后面的全部清空" if s["flush"] else ""))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--state", action="store_true")
    ap.add_argument("--from", dest="first", type=int, default=1)
    ap.add_argument("--to", dest="last", type=int, default=10**9)
    ap.add_argument("--rows", type=int, default=60)
    ap.add_argument("--zero", type=int, default=0)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    a.first, a.last = a.first + a.zero, a.last + a.zero
    d = read_state(a.file) if a.state else read_pipe(a.file)
    if a.json:
        print(json.dumps(d))
    elif a.state:
        tables(d, a, program(Path(a.file).with_suffix(".hex")))
    else:
        chart(d, a)
    return 0


if __name__ == "__main__":
    sys.exit(main())

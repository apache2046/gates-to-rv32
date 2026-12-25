#!/usr/bin/env python3
"""两个部件的数据，全部来自真实的仿真（书的生成器调用，打印一行 JSON）。

用法：python3 -B labdata.py hand      手算的例子：六条指令，每个周期几张表里各有什么、发生了什么
      python3 -B labdata.py lab       六个小程序 × 三颗处理器 × 三种存储器延迟的时空图
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "tools")]
import rvsim  # noqa: E402
import view  # noqa: E402
from env import tool_env  # noqa: E402


def make(folder: Path, *args: str) -> str:
    p = subprocess.run(["make", "-s", *args], cwd=folder, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        sys.exit(p.stdout[-1500:])
    return p.stdout


def nice(t: str) -> str:
    """反汇编的写法换回源程序里的。"""
    for rx, to in ((r"^addi zero, zero, 0$", "nop"), (r"^addi (\w+), zero, (-?\w+)$", r"li \1, \2"), (r"^addi (\w+), (\w+), 0$", r"mv \1, \2"), (r"^bne (\w+), zero, .*$", r"bnez \1, loop"),
                   (r"^csrrw zero, (\w+), (\w+)$", r"csrw \1, \2"), (r"^csrrs (\w+), (\w+), zero$", r"csrr \1, \2")):
        t = re.sub(rx, to, t)
    return t


# ───────────────────────── 手算的例子 ─────────────────────────
def hand() -> dict:
    make(HERE, "state-tomasulo", "PLUS=+lat=4", "WIDTH=1", "VIEW=--to 1")
    rows = [r for r in view.read_pipe(str(HERE / "build/tomasulo.pipe"))["rows"] if r["r"]]
    first = next(k for k, r in enumerate(rows) if r["insn"] & 0x7F == 0x03)                  # 第一条取数，就是 ①
    six = rows[first:first + 6]
    t0, last = six[0]["d"] - 1, max(r["r"] for r in six)
    no = {r["pc"]: k + 1 for k, r in enumerate(six)}
    insn = {r["pc"]: r["insn"] for r in six}
    abi = rvsim.ABI
    cycles = []
    for s in view.read_state(str(HERE / "build/tomasulo.state")):
        if not t0 < s["t"] <= last:
            continue
        t = s["t"]
        mine = {x["id"]: no[x["pc"]] for x in s["rob"] if x["pc"] in no}
        assert all(i == n for i, n in mine.items()), "六条指令应当正好占 ROB 的第 1 到第 6 项"

        def op(o, used):
            return None if not used else [1, view.number(o[2])] if o[0] else [0, o[1]]
        ev = []
        for r in six:
            k, name, rd = no[r["pc"]], nice(r["text"]), r["insn"] >> 7 & 31 if r["insn"] & 0x7F != 0x23 else 0
            if r["d"] == t:
                ev.append(["disp", k, f"派遣 #{k} `{name}`" + (f"，表里记下：`{abi[rd]}` 找 #{k}" if rd else "")])
            if r["x"] == t:
                ev.append(["exec", k, f"#{k} 的操作数齐了，" + ("开始算地址" if r["insn"] & 0x7F in (3, 0x23) else "开始算")])
            if r["m"] == t:
                ev.append(["mem", k, f"#{k} 的读请求发给存储器"])
        for b in s["bus"]:
            if b["id"] not in mine:
                continue
            who = [f"#{x['id']}" for x in s["rs"] + s["lsq"] for o in ("a", "b") if not x[o][0] and x[o][1] == b["id"] and view.uses(insn.get(x["pc"], 0))[o == "b"]]
            late = [f"正在派遣的 #{no[r['pc']]}" for r in six if r["d"] == t and s["rat"].get(r["insn"] >> 15 & 31) == b["id"] and view.uses(r["insn"])[0]]
            ev.append(["bus", b["id"], f"总线：#{b['id']} 的结果是 {view.number(b['val'])}" + (f"，{'、'.join(who + late)} 抄了下来" if who + late else "，眼下没有人在等它")])
        for r in six:
            k, rd = no[r["pc"]], r["insn"] >> 7 & 31 if r["insn"] & 0x7F != 0x23 else 0
            if r["c"] == t and not rd:
                ev.append(["exec", k, f"#{k} 的地址和值都齐了，只等提交"])
            if r["r"] == t:
                ev.append(["commit", k, f"提交 #{k}：" + (f"`{abi[rd]}` 写进寄存器堆" + ("" if s["rat"].get(rd) == k else f"。表里的 `{abi[rd]}` 已经归 #{s['rat'][rd]}，不动") if rd else "现在才写存储器")])
        cycles.append({"t": t - t0, "rat": [[abi[r], i] for r, i in s["rat"].items() if i in mine],
                       "rs": [[x["id"], op(x["a"], view.uses(insn[x["pc"]])[0]), op(x["b"], view.uses(insn[x["pc"]])[1])] for x in sorted(s["rs"], key=lambda x: x["id"]) if x["pc"] in no],
                       "lsq": [[x["id"], x["st"], x["addr"] if x["ak"] else None, op(x["a"], True), op(x["b"], bool(x["st"])), x["sent"], x["fin"]] for x in s["lsq"] if x["pc"] in no],
                       "rob": [[x["id"], abi[x["rd"]] if x["rd"] else "", x["done"], view.number(x["val"]) if x["done"] and x["rd"] else ""] for x in s["rob"] if x["pc"] in no], "ev": ev})
    single = [r for r in json.loads(make(HERE, "dualpipe-tomasulo", "DUAL=0", "PLUS=+lat=4", "VIEW=--json").strip().split("\n")[-1])["rows"] if r["pc"] in no and r["w"]]
    return {"total": last - t0, "single": max(r["w"] for r in single) - min(r["d"] for r in single) + 1,        # 从派遣第一条到提交最后一条；一次一条的流水线要多久
            "insns": [{"no": no[r["pc"]], "text": nice(r["text"]), "t": [r[k] - t0 for k in ("d", "x", "c", "r")], "m": r["m"] - t0 if r["m"] else 0} for r in six], "cycles": cycles}


# ───────────────────────── 时空图 ─────────────────────────
PROGS = [("gather", "loop", 21, 6), ("chase", "loop", 16, 6), ("copy4", "loop", 24, 6), ("alias", "", 13, 0), ("wrong", "", 16, 0), ("precise", "", 17, 0)]          # 从哪里画起，画几行，先跳过几圈
CORES = [("dual", []), ("ooo16", []), ("ooo64", ["ROB=64", "RS=32", "LSQ=16"])]
LATENCY = [0, 6, 20]


def lab() -> dict:
    import rvasm
    runs = {}
    for name, label, n, skip in PROGS:
        img = rvasm.assemble((HERE / f"prog/{name}.s").read_text(encoding="utf-8"))
        start = img.symbols[label] if label else 0
        for core, params in CORES:
            for lat in LATENCY:
                goal, log = (f"dualpipe-{name}", f"build/dual/{name}.pipe.log") if core == "dual" else (f"pipe-{name}", f"build/{name}.pipe.log")
                out = make(HERE, goal, "VIEW=--json", *([f"PLUS=+lat={lat}"] if lat else []), *params)
                rows = [r for r in json.loads(out.strip().split("\n")[-1])["rows"] if r["d"]]
                end = int(re.search(r"共 (\d+) 个周期", (HERE / log).read_text(encoding="utf-8")).group(1))
                k = [i for i, r in enumerate(rows) if r["pc"] == start][skip]
                pick = rows[k:k + n]
                t0 = min(r["d"] for r in pick) - 1
                keys = ("d", "x", "m", "w") if core == "dual" else ("d", "x", "m", "c", "r")
                runs[f"{name}/{core}/{lat}"] = {"end": end, "rows": [[r["pc"], nice(r["text"])] + [-1 if r[q] < 0 else max(0, r[q] - t0) if r[q] else 0 for q in keys] + [r["dead"] - t0 if r["dead"] else 0, r["trap"]] for r in pick]}
    return {"progs": [p[0] for p in PROGS], "cores": [c[0] for c in CORES], "lat": LATENCY, "runs": runs}


if __name__ == "__main__":
    print(json.dumps(hand() if sys.argv[1:] == ["hand"] else lab(), ensure_ascii=False, separators=(",", ":")))

#!/usr/bin/env python3
"""core_sys 的时空图：每条指令在每个周期走到了哪一级、在等什么。

    python3 sysview.py prog/wait.s                         汇编、仿真（逐条和 ISS 对照）、画图
    python3 sysview.py prog/x.s --config off_fastmul       换一种配置，写法见 cpu/sys/flow.py list
    python3 sysview.py prog/x.s --at loop:2 --n 20         从 loop 这条指令第 2 次进 D 段的那个周期开始，看 20 个周期
    python3 sysview.py prog/x.s -- --lat 5                 “--” 后面的原样交给仿真程序，这里是存储器的 latency
    加 --json 输出给画图脚本用的数据；--bug core_sys__refresh 换上一份写错的源文件

记号：F1 F2 D X M W 是六级；q 在取指队列里排队；同一级连着出现是在那里等；xx 被作废。
X 的等待分两种：X? 在等前面指令的结果，X/ 在等除法器。周期从图的左边沿开始数。
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "cpu/sys")]
import flow  # noqa: E402
import rvasm  # noqa: E402
import rvsim  # noqa: E402

BASE = 0x8000_0000
# 两份“够用的”cache，几乎不 miss：把存储器的影响排除在外，只看流水线自己。cache 怎么做是后面两章的事
IDEAL = {"ideal": "off_fastmul,IC_BYTES=16384,DC_BYTES=16384", "ideal_slowmul": "off_m,IC_BYTES=16384,DC_BYTES=16384",
         "ideal_no_m": "off,IC_BYTES=16384,DC_BYTES=16384"}


_HOOK = threading.RLock()                                   # 换文件清单的时候，别的线程先等一等


def expand(config: str) -> str:
    base, comma, rest = config.partition(",")
    return IDEAL.get(base, base) + comma + rest


def build(config: str, out: Path, monitor: bool = True, bug: str = "", fast: bool = False, swap: tuple[str, Path] | None = None) -> Path:
    """编译一份 core_sys。产物放在自己的目录里，不和 cpu/sys/build 混在一起。
    swap = ("muldiv", 文件)：用这个文件顶替 rtl/muldiv.sv（检查练习时用）。"""
    place = (out / ("view" if monitor else "sim") / (f"swap_{swap[1].parent.name}_{swap[1].stem}" if swap else ".")).resolve()
    if not monitor and not swap:                            # 文件清单不用改，几个线程可以同时编译
        flow.BUILD = place
        return flow.build(expand(config), bug=bug, fast=fast)
    view = str(HERE / "sysview.sv")
    with _HOOK:
        flow.BUILD, plain = place, flow.rtl_files

        def files(*args: str) -> list[str]:                 # flow 给什么参数，就原样转交；rtl_files 会再调用自己一次，不要加两遍
            got = plain(*args)
            if swap:
                got = [str(swap[1].resolve()) if f == f"rtl/{swap[0]}.sv" else f for f in got]
            return got + ([view] if monitor and view not in got else [])
        try:
            flow.rtl_files = files
            return flow.build(expand(config), bug=bug, fast=fast)
        finally:
            flow.rtl_files = plain


def assemble(source: Path, out: Path) -> tuple[Path, dict[str, int]]:
    """汇编，返回（.hex 文件, {标号: 地址}）"""
    if source.suffix != ".s":
        return source.resolve(), {}
    out.mkdir(parents=True, exist_ok=True)
    target, symbols = out / (source.stem + ".hex"), out / (source.stem + ".sym")
    if rvasm.main([str(source), "--base", hex(BASE), "-o", str(target), "--symbols", str(symbols)]):
        raise SystemExit(1)
    return target.resolve(), json.loads(symbols.read_text())


def simulate(program: Path, config: str, out: Path, options: list[str], bug: str = "", swap: tuple[str, Path] | None = None) -> tuple[str, str]:
    """返回（观察口的记录, 仿真程序说的话）。和 ISS 对不上时抛出 SystemExit。"""
    out.mkdir(parents=True, exist_ok=True)
    sim = build(config, out, bug=bug, swap=swap)
    with tempfile.TemporaryDirectory(dir=out) as d:
        p = flow.run([str(sim), str(program), *options], cwd=Path(d))
        log = (Path(d) / "sysview.log").read_text()
    if p.returncode:
        raise SystemExit(p.stdout.replace(str(ROOT) + "/", ""))
    return log, p.stdout.replace(str(ROOT) + "/", "")


def analyse(log: str) -> dict:
    """返回 {cycles, rows, flushes, irqs}。rows 的每一项是一条被切出来的指令：
        pc raw text   cells {周期: 级}   why {周期: 'use' 或 'div'}   killed 哪个周期被作废   src {周期: (来源1, 来源2)}"""
    rows: list[dict] = []
    queue: list[dict] = []                                  # 取指队列里的字
    word = in_d = in_x = in_m = in_w = None                 # 此刻各级里的那一行
    flushes, irqs, last, asked = [], [], 0, False
    for line in log.splitlines():
        p = line.split()
        if len(p) < 34:
            break
        t = last = int(p[0])
        f_valid, f_pc, f_fire = p[2] == "1", int(p[3], 16), p[4] == "1"
        pop = int(p[7])
        d_valid, d_pc, d_raw, d_go = p[9] == "1", int(p[10], 16), int(p[11], 16), p[12] == "1"
        x_valid, x_pc, x_go, x_use, x_div, s1, s2 = p[14] == "1", int(p[15], 16), p[16] == "1", p[17] == "1", p[18] == "1", p[19], p[20]
        m_valid, m_pc, m_done, commit, flush, flush_pc = p[22] == "1", int(p[23], 16), p[25] == "1", p[26] == "1", p[27] == "1", int(p[28], 16)

        irq, take, turn = p[30] == "1", p[31] == "1", p[33] == "1"
        if (irq and not asked) or take:
            irqs.append((t, "响应" if take else "请求"))
        asked = irq
        for name, valid, pc, row in (("X", x_valid, x_pc, in_x), ("M", m_valid, m_pc, in_m)):
            if valid != (row is not None) or (row and row["pc"] != pc):
                raise SystemExit(f"第 {t} 个周期 {name} 段的记录和推算的对不上")
        if d_valid and in_d is None:
            straddle = d_raw & 3 == 3 and d_pc & 2
            w = queue[1 if straddle and len(queue) > 1 else 0]
            cells = {w["first"] - 1: "F1"} | {k: "F2" for k in range(w["first"], w["fire"] + 1)} | {k: "q" for k in range(w["fire"] + 1, t)}
            in_d = {"pc": d_pc, "raw": d_raw, "text": rvsim.disasm(d_raw, d_pc), "cells": cells, "why": {}, "killed": None, "src": {}}
            rows.append(in_d)
        for name, row in (("D", in_d), ("X", in_x), ("M", in_m), ("W", in_w)):
            if row is not None:
                row["cells"][t] = name
        if in_x is not None:
            in_x["src"][t] = (s1, s2)
            if x_use or x_div:
                in_x["why"][t] = "use" if x_use else "div"

        # 时钟沿：谁往前走
        if flush:
            flushes.append((t, flush_pc))
            for row in (in_d, in_x):
                if row is not None:
                    row["killed"] = t
            if in_m is not None and m_done and not commit:
                in_m["killed"] = t
        in_w = in_m if m_done and commit else None
        if m_done:
            in_m = None
        if x_go:
            in_m, in_x = in_x, None
        if d_go and not flush:
            in_x, in_d = in_d, None
        del queue[:pop]
        if f_valid and (word is None or word["pc"] != f_pc):
            word = {"pc": f_pc, "first": t}
        if f_fire:
            queue.append({**word, "fire": t})
            word = None
        if flush or turn:                                   # 静态预测从 D 段改向：后面取来的都不要了，D、X 照走
            word = None
            queue.clear()
        if flush:
            in_d = in_x = None
    return {"cycles": last, "rows": rows, "flushes": flushes, "irqs": irqs}


def window(d: dict, t0: int, n: int) -> dict:
    """只留从第 t0 个周期开始的 n 个周期，重新从 1 编号。"""
    rows = []
    for r in d["rows"]:
        cut = {k: {t - t0 + 1: v for t, v in r[k].items() if t0 <= t < t0 + n} for k in ("cells", "why", "src")}
        dead = r["killed"] - t0 + 1 if r["killed"] is not None else None
        if any(c != "q" for c in cut["cells"].values()):
            rows.append({**r, **cut, "killed": dead})
    return {"cycles": n, "rows": rows, "flushes": [(t - t0 + 1, pc) for t, pc in d["flushes"] if t0 <= t < t0 + n],
            "irqs": [(t - t0 + 1, what) for t, what in d["irqs"] if t0 <= t < t0 + n]}


def cell(row: dict, t: int) -> str:
    name = row["cells"].get(t, "")
    if not name:
        return "xx" if row["killed"] is not None and t == row["killed"] + 1 else ""
    return name + {"use": "?", "div": "/"}.get(row["why"].get(t, ""), "")


def text_view(d: dict) -> str:
    n, rows = d["cycles"], d["rows"]
    width = max([len(r["text"]) for r in rows] + [8])
    out = ["周期" + " " * (width + 7) + "".join(f"{t:<4d}" for t in range(1, n + 1))]
    out += [f"{r['pc'] & 0xffff:04x}  {r['text']:<{width}}     " + "".join(f"{cell(r, t):<4}" for t in range(1, n + 1)) for r in rows]
    out += [f"第 {t} 个周期：{'外面来了中断请求' if what == '请求' else '响应中断'}" for t, what in d["irqs"]]
    return "\n".join(t.rstrip() for t in out)


def view(program: Path, config: str = "ideal", at: str = "", n: int = 24, out: Path = Path("build"), options: list[str] = (), bug: str = "") -> tuple[dict, str]:
    """跑一遍，返回（要看的那一段, 仿真程序的结论）。at 写成 “标号” 或 “标号:第几次”。"""
    hexfile, symbols = assemble(program, out)
    log, said = simulate(hexfile, config, out, list(options), bug)
    d = analyse(log)
    label, _, times = at.partition(":")
    if label and label not in symbols:
        raise SystemExit(f"{program} 里没有标号 {label}")
    hits = [min(t for t, c in r["cells"].items() if c == "D") for r in d["rows"] if not label or r["pc"] == symbols[label]]
    if len(hits) < int(times or 1):
        raise SystemExit(f"{label} 只执行到 {len(hits)} 次")
    t0 = hits[int(times or 1) - 1]
    return window(d, t0, min(n, d["cycles"] - t0 + 1)), next(line for line in said.splitlines() if line.startswith("PASS"))


def extra(d: dict, first: int, end: int, which: int) -> int:
    """从地址 first 到 end（不含）的这一段第 which 次执行时，M 段一共空等了几个周期。
    从第一条进 X 段算起；一个周期都不用等的话，n 条指令之后，end 那条应当在 n + 1 个周期之后进 M。"""
    def enter(pc: int, stage: str) -> int:
        return [min(t for t, c in r["cells"].items() if c == stage) for r in d["rows"] if r["pc"] == pc and stage in r["cells"].values()][which - 1]
    return enter(end, "M") - enter(first, "X") - 1 - (end - first) // 4


def main() -> int:
    argv, options = sys.argv[1:], []
    if "--" in argv:
        k = argv.index("--")
        argv, options = argv[:k], argv[k + 1:]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("program", type=Path)
    ap.add_argument("--config", default="ideal")
    ap.add_argument("--at", default="", help="从哪条指令开始：标号，或者 标号:第几次")
    ap.add_argument("--n", type=int, default=24, help="看多少个周期")
    ap.add_argument("--bug", default="")
    ap.add_argument("--build", type=Path, default=Path("build"))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    d, said = view(a.program, a.config, a.at, a.n, a.build, options, a.bug)
    print(json.dumps(d) if a.json else text_view(d) + "\n" + said)
    return 0


if __name__ == "__main__":
    sys.exit(main())

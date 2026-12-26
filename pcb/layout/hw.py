#!/usr/bin/env python3
"""两台水波机：出题、仿真、对答案。最短几步，由 lee.py 说了算。

    hw.py test                  400 道随机题，再加上 12 格的小地图能出的 4096 道题，两台都做
    hw.py test --dut 文件       只考这一份（文件名里有 queue 的当 lee_queue，否则当 lee_row）
    hw.py bugs                  bugs/ 里的七处错，一次放进去一处，看考题抓不抓得住
    hw.py race                  三张大地图：空地、迷宫、count4 的正反两面，各要几个周期；--dut 换掉 lee_row
    hw.py size                  综合、布局布线：放进 FPGA 有多大、跑多快
"""
from __future__ import annotations

import argparse
import json
import random
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import lee
from parts import wide

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"


# ---- 出题 ------------------------------------------------------------------------------------
def blank(w: int, h: int, fill=True) -> list:
    """两面都空着，只有最外一圈是墙。free[面][y][x]。"""
    return [[[fill and 0 < x < w - 1 and 0 < y < h - 1 for x in range(w)] for y in range(h)] for _ in (0, 1)]


def scatter(rnd, w, h) -> list:
    """随机撒墙，有的稀有的密；有时候反面全封死，变成单面板。"""
    free, dense, one = blank(w, h), rnd.choice((0.1, 0.25, 0.4)), rnd.random() < 0.4
    return [[[c and rnd.random() > dense and not (one and s) for c in row] for row in side]
            for s, side in enumerate(free)]


def maze(rnd, w, h) -> list:
    """只有一条路的迷宫，走廊宽一格，只在正面。"""
    free = blank(w, h, False)
    side, todo = free[0], [(1, 1)]
    side[1][1] = True
    while todo:
        y, x = todo[-1]
        ways = [(dy, dx) for dy, dx in ((-2, 0), (2, 0), (0, -2), (0, 2))
                if 0 < y + dy < h - 1 and 0 < x + dx < w - 1 and not side[y + dy][x + dx]]
        if not ways:
            todo.pop()
            continue
        dy, dx = rnd.choice(ways)
        side[y + dy // 2][x + dx // 2] = side[y + dy][x + dx] = True
        todo.append((y + dy, x + dx))
    return free


def case(free, start, goal) -> str:
    """一道题写成文字：每行地图一个十六进制数（1 是墙，反面在高位），再写起点、终点、答案、能到几格。"""
    w, h = len(free[0][0]), len(free[0])
    out = []
    for y in range(h):
        bits = 0
        for s in (0, 1):
            for x in range(w):
                bits |= (not free[s][y][x]) << (s * w + x)
        out.append(f"{bits:x}")
    ring = lee.wave(free, start, goal)
    reach = len(lee.wave(free, start, None))
    ends = [v for s, y, x in (start, goal) for v in (y, s * w + x)]
    return "\n".join([*out, " ".join(map(str, [*ends, ring.get(goal, -1), reach]))])


def pick(rnd, free) -> tuple:
    cells = [(s, y, x) for s in (0, 1) for y, row in enumerate(free[s]) for x, c in enumerate(row) if c]
    return (rnd.choice(cells), rnd.choice(cells)) if cells else (None, None)


def write(f: Path, cases: list[str]) -> Path:
    BUILD.mkdir(exist_ok=True)
    f.write_text(f"{len(cases)}\n" + "\n".join(cases) + "\n", encoding="ascii")
    return f


def randoms(n: int, w: int, h: int, seed: int) -> list[str]:
    rnd, out = random.Random(seed), []
    while len(out) < n:
        free = scatter(rnd, w, h)
        a, b = pick(rnd, free)
        if a:
            out.append(case(free, a, a if len(out) % 40 == 0 else b))             # 偶尔起点就是终点
    return out


def every() -> list[str]:
    """正面 4 x 3 格，反面封死：对角的两格是起点和终点，其余 10 格是不是墙，1024 种全都试；两条对角线，两个方向。"""
    out = []
    for a, b in (((0, 1, 1), (0, 3, 4)), ((0, 3, 4), (0, 1, 1)), ((0, 1, 4), (0, 3, 1)), ((0, 3, 1), (0, 1, 4))):
        rest = [(0, y, x) for y in (1, 2, 3) for x in (1, 2, 3, 4) if (0, y, x) not in (a, b)]
        for m in range(1024):
            free = blank(6, 5)
            free[1] = [[False] * 6 for _ in range(5)]
            for i, (_, y, x) in enumerate(rest):
                free[0][y][x] = not m >> i & 1
            out.append(case(free, a, b))
    return out


# ---- 仿真 ------------------------------------------------------------------------------------
def tool(*cmd) -> tuple[int, str]:
    p = subprocess.run([str(c) for c in cmd], cwd=HERE, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT)
    text = p.stdout.decode("utf-8", "replace")
    return p.returncode, "\n".join(t for t in text.splitlines()
                                   if "constant selects in always_" not in t and "$finish called" not in t)


def simulate(dut: str, cases: Path, w: int, h: int, q: int = 256) -> tuple[int, str]:
    row = "queue" not in Path(dut).name
    out = BUILD / f"{Path(dut).stem}_{w}x{h}.vvp"
    rc, text = tool("iverilog", "-g2012", "-Wall", "-Wno-timescale", f"-Ptb_lee.W={w}", f"-Ptb_lee.H={h}",
                    f"-Ptb_lee.Q={q}", f"-Ptb_lee.ROW={int(row)}", "-s", "tb_lee", "-o", out,
                    dut, "lee_queue.sv" if row else "lee_row.sv", "tb_lee.sv")
    if rc:
        return rc, text
    rc, text = tool("vvp", "-n", out, f"+cases={cases}")
    return rc, text


def papers() -> list[tuple]:
    """两份考卷：(名字, 文件, 宽, 高)。"""
    return [("随机", write(BUILD / "random.txt", randoms(400, 16, 12, 1)), 16, 12),
            ("穷举", write(BUILD / "every.txt", every()), 6, 5)]


def test(duts: list[str]) -> int:
    bad, both = 0, papers()
    for dut in duts:
        for what, f, w, h in both:
            rc, text = simulate(dut, f, w, h)
            bad += rc != 0
            print(f"  {what}　" + "\n".join(t for t in text.splitlines() if not t.startswith(("FATAL", "       "))))
    return 1 if bad else 0


def one_bug(f: Path, both: list[tuple]) -> tuple[str, list[str]]:
    """把 f 里写的那处错放进去，两份卷子各考一遍。返回 (名字, [第几题露馅，怎么说的])。"""
    said = dict(t.split("：", 1) for t in f.read_text(encoding="utf-8").strip().split("\n"))
    text = (HERE / said["文件"]).read_text(encoding="utf-8")
    if text.count(said["找"]) != 1:
        sys.exit(f"{f.name}：{said['文件']} 里找不到要改的那一行")
    out = BUILD / f"{f.stem}.sv"
    out.write_text(text.replace(said["找"], said["换"]), encoding="utf-8")
    hits = []
    for _, cases, w, h in both:
        rc, text = simulate(str(out), cases, w, h)
        hits.append(next((t.strip() for t in text.splitlines() if "题：" in t), text.strip()[:80]) if rc else "")
    return f.stem, hits


def bugs() -> int:
    """bugs/ 里的错，一次一处。"""
    files, both, missed = sorted((HERE / "bugs").glob("*.txt")), papers(), 0
    with ThreadPoolExecutor(3) as pool:
        for name, hits in pool.map(lambda f: one_bug(f, both), files):
            missed += not any(hits)
            why = next((t.split("：", 1)[1] for t in hits if t), "两份卷子都没有抓住")
            where = "，".join(f"{q[0]}卷{t.split('：')[0].replace(' ', '')}" if t else f"{q[0]}卷没抓住"
                             for q, t in zip(both, hits))
            print(f"  {wide(name, 12)}{wide(where, 32)}{why}")
    print(f"{'FAIL' if missed else 'PASS'}  {len(files)} 处错，漏掉 {missed} 处")
    return 1 if missed else 0


def size(side: int) -> int:
    """放进 iCE40UP5K：地图 side x side，两面。脚不够多，外面套一层移位寄存器（fit.sv）。"""
    print(f"  {side} x {side} 格、两面      逻辑单元        块 RAM     最高频率")
    for dut in ("lee_queue.sv", "lee_row.sv"):
        row = int("row" in dut)
        rc, text = tool("yosys", "-q", "-p", f"read_verilog -sv lee_queue.sv lee_row.sv fit.sv; "
                        f"chparam -set ROW {row} -set W {side} -set H {side} fit; "
                        "synth_ice40 -spram -top fit -json build/fit.json")
        if rc:
            print(text)
            return 1
        rc, text = tool("nextpnr-ice40", "--up5k", "--package", "sg48", "--json", "build/fit.json",
                        "--pcf-allow-unconstrained", "--freq", "20", "--seed", "1")
        if rc:
            print("\n".join(text.splitlines()[-5:]))
            return 1
        lc = re.search(r"ICESTORM_LC:\s+(\d+)/\s*(\d+)", text)
        ram = re.search(r"ICESTORM_RAM:\s+(\d+)/\s*(\d+)", text)
        mhz = re.findall(r"Max frequency for clock '[^']*': ([\d.]+) MHz", text)[-1]
        print(f"  {wide(Path(dut).stem, 20)}{lc[1]:>6} / {lc[2]}{ram[1]:>7} / {ram[2]}{float(mhz):8.1f} MHz")
    return 0


def maps() -> list[tuple]:
    """三张大地图：(名字, free, 起点, 终点)。第三张是真的板：count4 的正反两面，别的线都布好了。"""
    from board_map import around_net
    free, start, goal = around_net("count4", "/CLR_N", 0.25)
    return [("空地 64 x 64", blank(64, 64), (0, 32, 1), (0, 32, 62)),
            ("迷宫 64 x 64", maze(random.Random(3), 64, 64), (0, 1, 1), (0, 61, 61)),
            (f"count4 {len(free[0][0])} x {len(free[0])}", free, start, goal)]


def clocks(dut: str, k: int, free, start, goal) -> int:
    """在第 k 张大地图上要几个周期；答案不对就停下。"""
    f = write(BUILD / f"race{k}.txt", [case(free, start, goal)])
    rc, text = simulate(dut, f, len(free[0][0]), len(free[0]), 1024)
    if rc:
        sys.exit(text)
    return int(text.split("一共 ")[1].split(" ")[0])


def race(as_json: bool, dut: str) -> int:
    rows = []
    for k, (name, free, start, goal) in enumerate(maps()):
        t0 = time.perf_counter()
        ring = lee.wave(free, start, goal)
        soft = time.perf_counter() - t0
        rows.append({"map": name, "steps": ring[goal], "looked": len(ring), "python_ms": round(soft * 1000, 1),
                     "queue": clocks("lee_queue.sv", k, free, start, goal), "row": clocks(dut, k, free, start, goal)})
    if as_json:
        print(json.dumps(rows, ensure_ascii=False))
        return 0
    print("  地图               最短几步    看过几格     一格一格     一行一行（周期）    Python")
    for q in rows:
        print(f"  {wide(q['map'], 18)}{q['steps']:8d}{q['looked']:12d}{q['queue']:12d}{q['row']:13d}"
              f"{q['python_ms']:16.0f} ms")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["test", "bugs", "race", "size"])
    ap.add_argument("--dut")
    ap.add_argument("--side", type=int, default=64)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.what == "test":
        return test([a.dut] if a.dut else ["lee_queue.sv", "lee_row.sv"])
    return bugs() if a.what == "bugs" else race(a.json, a.dut or "lee_row.sv") if a.what == "race" else size(a.side)


if __name__ == "__main__":
    sys.exit(main())

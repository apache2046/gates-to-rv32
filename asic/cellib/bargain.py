#!/usr/bin/env python3
"""库里每一种组合功能，和“用别的单元拼出来”比面积、比快慢。延迟只看推 5 fF 的时候；推得更重谁快，见 cross.py（make load）。

    python3 bargain.py              拼出来更小的、一样大的、大得最多的各列一段（make bargain）
    python3 bargain.py --all        全部
    python3 bargain.py --json       给画图和写表的脚本用
    python3 bargain.py xor3_1 …     只看几个

拼法由 cheapest.cpp 穷举得来：所有“中间结果只用一次”的拼法都试过，四个输入以内再加上“有一个中间结果用了几次”的。
每个拼法都重新算一遍真值表，确认功能相同，再用 mini.py 查表算延迟（输入边沿 50 ps，输出带 5 fF，没有算连线）。
"""
from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from lib import B, HERE, canon, inputs, load, ordinary, outputs, sites, truth
from mini import Mini

MOST = {1: 9, 2: 14, 3: 16, 4: 13, 5: 12, 6: 11}      # 每种输入个数最多找到几格：再大就要等很久，也没有必要


def build() -> str:
    exe, src = B / "cheapest", HERE / "cheapest.cpp"
    if not exe.exists() or exe.stat().st_mtime < src.stat().st_mtime:
        B.mkdir(exist_ok=True)
        r = subprocess.run(["c++", "-O2", "-std=c++17", "-o", str(exe), str(src)], capture_output=True, text=True)
        if r.returncode:
            sys.exit("编译 cheapest.cpp 出错：\n" + r.stderr[-1500:])
    return str(exe)


def functions(L: dict) -> dict:
    """（输入个数, 功能）→ 做这件事最小的单元。同一种功能有几个大小号，只留最小的；一样小的留 1 号。"""
    small: dict = {}
    for c in L.values():
        if ordinary(c):
            n = len(inputs(c))
            k = (n, canon(truth(c, outputs(c)[0]), n))
            rank = lambda d: (sites(d), d["drive"] != 1, d["drive"])
            if k not in small or rank(c) < rank(small[k]):
                small[k] = c
    return small


def cheapest(k, small: dict, exe: str) -> tuple[int | None, int, str]:
    c, n = small[k], k[0]
    menu = "".join(f"{d['short']} {sites(d)} {len(inputs(d))} {truth(d, outputs(d)[0]):x}\n" for j, d in small.items() if j != k)
    r = subprocess.run([exe, str(n), f"{truth(c, outputs(c)[0]):x}", str(MOST[n])] + (["共用"] if n <= 4 else []), input=menu, capture_output=True, text=True, check=True)
    cost, seen, *rest = r.stdout.strip().split(" ", 2)
    return (None if cost == "-" else int(cost)), int(seen), rest[0] if rest else ""


def table(names: list[str] | None = None) -> list[dict]:
    L = load()
    small, exe = functions(L), build()
    keys = [k for k in small if k[0] > 1 and (not names or small[k]["short"] in names)]
    with ThreadPoolExecutor(2) as pool:
        found = list(pool.map(lambda k: cheapest(k, small, exe), keys))
    rows = []
    for k, (cost, seen, text) in zip(keys, found):
        c, n = small[k], k[0]
        a = Mini(f"y = {c['short']}({', '.join('abcdef'[:n])})", L)
        row = {"cell": c["short"], "n": n, "sites": sites(c), "ps": a.delay(), "cin": max(a.cin().values()), "seen": seen, "other": text, "other_sites": cost}
        if cost is not None:
            b = Mini(text, L)
            if list(b.truth().values()) != list(a.truth().values()):
                sys.exit(f"FAIL  {c['short']}：拼出来的功能不一样：{text}")
            row |= {"other_ps": b.delay(), "other_cin": max(b.cin().values())}
        rows.append(row)
    return rows


def show(title: str, rows: list[dict]) -> None:
    print(f"\n{title}\n  单元        格   延迟    别的拼法：格   延迟")
    for r in rows:
        if r["other_sites"] is None:
            print(f"  {r['cell']:<11}{r['sites']:>3}{r['ps']:>6.0f} ps      {MOST[r['n']]} 格以内拼不出来")
        else:
            print(f"  {r['cell']:<11}{r['sites']:>3}{r['ps']:>6.0f} ps   {r['other_sites']:>10}{r['other_ps']:>6.0f} ps   {r['other']}")


def main(argv: list[str]) -> int:
    names = [a for a in argv if not a.startswith("-")]
    rows = table(names or None)
    if "--json" in argv:
        print(json.dumps(rows, ensure_ascii=False))
        return 0
    have = [r for r in rows if r["other_sites"] is not None]
    gain = lambda r: r["other_sites"] / r["sites"]
    if names or "--all" in argv:
        show("全部", sorted(rows, key=lambda r: (r["n"], r["cell"])))
    else:
        show("拼出来反而更小（延迟是推 5 fF 时的；推得更重，有五种会反过来，见 make load）", sorted((r for r in have if gain(r) < 1), key=gain))
        show("拼出来一样大", [r for r in have if gain(r) == 1])
        show("拼出来大得最多的十种", sorted(have, key=gain, reverse=True)[:10])
    print(f"\nPASS  {len(have)} 种拼法的真值表都和原来的单元相同")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

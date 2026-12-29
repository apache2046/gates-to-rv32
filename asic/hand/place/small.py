#!/usr/bin/env python3
"""一个读得完的布局程序：标准单元一行一行摆，线长用半周长估，反复试着对调。只用标准库，不用装版图工具。

    python3 small.py                          32 位加法器：随便摆 → 按位按级摆 → 搜索，每一步打印线长
    python3 small.py --moves 200000 --seed 3  多试几步，换个种子
    python3 small.py --svg build/small.svg    把摆好的样子画出来

数据在 data/add32.json：每个单元占几格、每只脚在单元里的什么地方，都从工艺库的 LEF 里抄来。一格宽 0.46 µm，一行高 2.72 µm。
"""
from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE, ROW = 0.46, 2.72


class Board:
    """一块地，一份网表，一种摆法。at[单元] = (第几行, 第几格)。"""

    def __init__(self, name: str = "add32"):
        d = json.loads((HERE / "data" / f"{name}.json").read_text(encoding="utf-8"))
        self.rows, self.sites = d["rows"], d["sites"]
        self.width = {c: w for c, w, _ in d["cells"]}
        self.pins = {c: p for c, _, p in d["cells"]}                      # [(线, 脚的 x, 脚的 y)]，µm，从单元左下角算起
        self.ports = {int(n): xy for n, xy in d["ports"].items()}         # 从外面进来的线，引脚在边上哪里
        self.taps = {(r, s) for r, s in d["taps"]}                        # 阱接触占着的格子，谁也不许压
        self.hint = d["hint"]                                             # 每个单元属于第几位、第几级
        self.nets: dict[int, list] = {}
        for c, pins in self.pins.items():
            for n, x, y in pins:
                self.nets.setdefault(n, []).append((c, x, y))
        self.at: dict[str, tuple[int, int]] = {}

    # ── 这种摆法行不行，有多好 ──
    def wrong(self, at: dict) -> str | None:
        """合法吗？单元在行里、不出界、不重叠、不压阱接触。返回第一处毛病。"""
        used = {t: "阱接触" for t in self.taps}
        for c, w in self.width.items():
            if c not in at:
                return f"{c} 没有摆"
            r, s = at[c]
            if r != int(r) or s != int(s) or not (0 <= r < self.rows and 0 <= s <= self.sites - w):
                return f"{c} 在第 {r} 行第 {s} 格，出界了，或者没有对齐格子"
            for x in range(s, s + w):
                if (r, x) in used:
                    return f"第 {r} 行第 {x} 格上，{c} 和{used[r, x]}重叠"
                used[r, x] = " " + c
        return None

    def span(self, n: int, at: dict) -> float:
        """一根线的半周长：包住它全部脚的矩形，宽加高。奇数行的单元上下翻，脚的高低也跟着翻。"""
        xs, ys = [p[0] for p in self.ports.get(n, ())], [p[1] for p in self.ports.get(n, ())]
        for c, x, y in self.nets[n]:
            r, s = at[c]
            xs.append(s * SITE + x)
            ys.append(r * ROW + (ROW - y if r % 2 else y))
        return max(xs) - min(xs) + max(ys) - min(ys)

    def length(self, at: dict) -> float:
        return sum(self.span(n, at) for n in self.nets)

    # ── 起点 ──
    def pour(self, order: list[str]) -> dict:
        """按给的次序一行一行倒进去，从最上面一行开始，每行从右往左，碰到阱接触就跳过去。多出来的空格，一部分平均留在每一行的左边。"""
        at, r = {}, self.rows - 1
        spare = (self.rows * self.sites - len(self.taps) - sum(self.width.values())) // self.rows // 3
        x = self.sites
        for c in order:
            w = self.width[c]
            while True:
                x -= w
                while x >= 0 and any((r, q) in self.taps for q in range(x, x + w)):
                    x -= 1
                if x >= (spare if r else 0):
                    break
                r, x = r - 1, self.sites
                if r < 0:
                    raise ValueError("放不下")
            at[c] = (r, x)
        return at

    def anyhow(self, seed: int = 1) -> dict:
        """随便摆。"""
        order = sorted(self.width)
        random.Random(seed).shuffle(order)
        order.sort(key=lambda c: -self.width[c] // 4)                     # 宽的先倒，免得最后塞不下
        return self.pour(order)

    def by_bits(self) -> dict:
        """知道这是加法器的人会这样摆：一级逻辑占一行，从上到下就是信号的走向；行里按位排，第 0 位在右。"""
        by_level: dict[int, list] = {}
        for c in self.width:
            by_level.setdefault(self.hint[c][1], []).append(c)
        return self.pour([c for lev in sorted(by_level) for c in sorted(by_level[lev], key=lambda c: self.hint[c][0])])

    # ── 改进 ──
    def improve(self, at: dict, moves: int = 60000, seed: int = 1, hot: float = 6.0, cold: float = 0.05) -> dict:
        """两种小动作：一样宽的两个单元对调；同一行里挨着的两个对调。变短就留下；变长也偶尔留下，越到后来越不肯。"""
        rnd, at = random.Random(seed), dict(at)
        cells = list(self.width)
        same: dict[int, list] = {}
        for c in cells:
            same.setdefault(self.width[c], []).append(c)
        cost = {n: self.span(n, at) for n in self.nets}
        next_to = {(r, s): c for c, (r, s) in at.items()}                 # 每个单元从哪一格开始：找右边的邻居用
        for k in range(moves):
            t = hot * (cold / hot) ** (k / moves)
            a = rnd.choice(cells)
            (r, s), w = at[a], self.width[a]
            if rnd.random() < 0.7:
                b = rnd.choice(same[w])
                new = {a: at[b], b: (r, s)}
            else:
                b = next_to.get((r, s + w))
                if not b:
                    continue
                new = {b: (r, s), a: (r, s + self.width[b])}
            if a == b:
                continue
            old = {a: at[a], b: at[b]}
            at.update(new)
            touched = {n for c in new for n, _, _ in self.pins[c]}
            now = {n: self.span(n, at) for n in touched}
            d = sum(now.values()) - sum(cost[n] for n in touched)
            if d <= 0 or rnd.random() < math.exp(-d / t):
                cost.update(now)
                for c in old:
                    next_to.pop(old[c], None)
                next_to.update({at[c]: c for c in new})
            else:
                at.update(old)
        return at

    def svg(self, at: dict, path: Path) -> None:
        k, h = 14, 34                                                     # 一格画多宽，一行画多高
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.sites * k} {self.rows * h}"><rect width="100%" height="100%" fill="#fff"/>']
        top = max(lev for _, lev in self.hint.values())
        for c, (r, s) in at.items():
            bit, lev = self.hint[c]
            out.append(f'<rect x="{s * k}" y="{(self.rows - 1 - r) * h}" width="{self.width[c] * k}" height="{h}" fill="hsl({210 - 170 * lev / top:.0f} 70% {78 - 24 * bit / 31:.0f}%)" stroke="#456" stroke-width="0.8"><title>{c}：第 {bit} 位，第 {lev} 级</title></rect>')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(out) + "</svg>\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--moves", type=int, default=60000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--svg", type=Path)
    a = ap.parse_args()
    b = Board()
    print(f"{len(b.width)} 个单元，{len(b.nets)} 根线，{b.rows} 行 × {b.sites} 格，填了 {100 * sum(b.width.values()) / (b.rows * b.sites - len(b.taps)):.0f}%")
    rand = b.anyhow(a.seed)
    print(f"随便摆：        {b.length(rand):6.0f} µm")
    print(f"随便摆 + 搜索： {b.length(b.improve(rand, a.moves, a.seed)):6.0f} µm")
    hand = b.by_bits()
    print(f"按位按级摆：    {b.length(hand):6.0f} µm")
    best = b.improve(hand, a.moves, a.seed)
    print(f"按位按级 + 搜索：{b.length(best):5.0f} µm")
    print("PASS  摆法合法" if not b.wrong(best) else "FAIL  " + str(b.wrong(best)))
    if a.svg:
        b.svg(best, a.svg)
        print(f"画在 {a.svg}")


if __name__ == "__main__":
    main()

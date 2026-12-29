"""耐心：同一个棍棒图，把多出来的宽度随机地分给各个空当，换随机种子，一次一次布线，直到有一次不撞。

    find(名字, [棍棒图, …], 引脚, 几格, …)   → 布好线的 Cell，或者 None（把撞得最少的一次留在 .best 里）

一个人画单元时做的就是这件事：这里挪开一点，那里换个次序，再试一遍。
"""
from __future__ import annotations

import os
import random
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from stick import SITE, Cell

JOBS = int(os.environ.get("JOBS") or 3)


def spread(text: str, spare: int, r: random.Random) -> str:
    """把 spare（nm）切成 20 nm 一份，随机撒进栅极和接触之间。栅极的格子是 20 nm，所以接触两边要一起动。"""
    t = text.split()
    slots = [i for i, x in enumerate(t) if i and i < len(t) - 1 and x not in ("||",) and x[0] not in "[>"]        # 每个接触（或串联的中间点）
    extra = {i: 0 for i in slots}
    for _ in range(spare // 20):
        extra[r.choice(slots)] += 10
    out = []
    for i, x in enumerate(t):
        e = extra.get(i, 0)
        out += [f">{e / 1000:g}", x, f">{e / 1000:g}"] if e else [x]
    return " ".join(out)


def find(name: str, sticks: list[str], pins: dict, sites: int, tries: int = 60, iters: int = 120, seconds: float = 600, seed: int = 1, say=print, **k) -> Cell | None:
    r, t0, best = random.Random(seed), time.time(), None
    base = {s: Cell(name, s, pins, **k).least for s in sticks}

    def one(n: int) -> Cell:
        rr = random.Random(r.random() + n)
        s = rr.choice(sticks)
        spare = sites * SITE - base[s]
        if spare < 0:
            raise ValueError(f"{name}：{sites} 格放不下，至少要 {base[s] / SITE:.2f} 格")
        c = Cell(name, spread(s, int(spare * rr.choice((0, 0.5, 0.8, 1))), rr), pins, sites=sites, seed=rr.randrange(1, 10 ** 6), iters=iters, **k)
        c.route()
        return c
    with ThreadPoolExecutor(JOBS) as ex:
        todo, n = {ex.submit(one, i) for i in range(JOBS)}, JOBS
        while todo:
            done, todo = wait(todo, return_when=FIRST_COMPLETED)
            for f in done:
                c = f.result()
                if best is None or (c.left, c.length) < (best.left, best.length):
                    best = c
                    say(f"  {name}：第 {n} 次附近，还撞 {c.left} 处，{c.sites} 格，线长 {c.length} µm，{time.time() - t0:.0f} 秒", flush=True)
                if n < tries and best.left and time.time() - t0 < seconds:
                    todo.add(ex.submit(one, n))
                    n += 1
    find.best = best
    return best if best.left == 0 else None

"""把一批网表放在同一把尺子下：每份都用 tune.py 调到同一串目标延迟，再看每个延迟下谁最小。

    t = Table([900, 1000, 1200, 1500, 2000])
    t.add("工具", {"bk speed 1000": m1, …})       一方有几份网表就给几份，每个目标延迟只留最小的那份
    t.add("手工", {"bk": m2, …})
    print(t)

arrive_of：一个函数，给它网表，它说哪些输入早到或晚到（见 tune.Problem 的 arrive）。

份数多的时候分两轮：先每份粗调一遍，离最好的成绩不远的（差 near 以内）才细调。
"""
from __future__ import annotations

import json
import multiprocessing
import os
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import judge as J  # noqa: E402
import tune as T  # noqa: E402

JOBS = int(os.environ.get("JOBS", "2"))


def pack(m: dict) -> bytes:
    """几百份大网表摊开放在内存里要十几 GB，压起来只要几十 MB；轮到谁，谁在自己的进程里解开。"""
    return zlib.compress(json.dumps(m).encode(), 1)


def unpack(m) -> dict:
    return json.loads(zlib.decompress(m)) if isinstance(m, bytes) else m


def _one(a):
    os.nice(10)
    side, name, m, targets, kw = a
    m = unpack(m)
    kw = dict(kw)
    arrive = kw.pop("arrive_of", None)
    try:
        if arrive:
            kw["arrive"] = arrive(m)
        return side, name, T.tune(m, targets, **kw)
    except Exception as e:                                                  # noqa: BLE001
        return side, name, repr(e)[:300]


def work(func, jobs, n: int = JOBS):
    """几个进程一起干，出来一个给一个。"""
    if n <= 1 or len(jobs) <= 1:
        yield from map(func, jobs)
        return
    with multiprocessing.get_context("fork").Pool(n) as pool:
        yield from pool.imap_unordered(func, jobs)


class Table:
    def __init__(self, targets, quick: float = 0, near: float = 0.05, **tune_args):
        self.targets, self.args, self.quick, self.near, self.best, self.tried = sorted(targets), tune_args, quick, near, {}, {}

    def _round(self, side, nets, **kw) -> dict:
        """每份网表调一遍，出来一个就和现在的最好成绩比。返回 {名字: {目标: 面积}}；网表只留赢家的，几百份大网表一起留着要几十 GB。"""
        out, best = {}, self.best[side]
        for _, name, rows in work(_one, [(side, k, m, self.targets, {**self.args, **kw}) for k, m in nets.items()]):
            if isinstance(rows, str):
                print(f"  {side} {name}：{rows}", flush=True)
                continue
            out[name] = {r["target"]: r["area"] for r in rows}
            for r in rows:
                if r["target"] not in best or r["area"] < best[r["target"]]["area"] - 1e-6:
                    best[r["target"]] = {**r, "how": name}
        return out

    def add(self, side: str, nets: dict, check=None, **more) -> "Table":
        T.binary()
        best = self.best.setdefault(side, {})
        self.tried[side] = self.tried.get(side, 0) + len(nets)
        if self.quick and len(nets) > 8:
            got = self._round(side, nets, **{**more, "moves": self.quick})
            low = {t: min((r[t] for r in got.values() if t in r), default=1e9) for t in self.targets}
            nets = {k: m for k, m in nets.items() if any(t in got.get(k, {}) and got[k][t] <= (1 + self.near) * low[t] for t in self.targets)}
            print(f"  {side}：粗调以后留下 {len(nets)} 份细调", flush=True)
        self._round(side, nets, **more)
        if check:
            for r in best.values():
                bad = check(r["net"])
                if bad:
                    raise SystemExit(f"{side} {r['how']}：{bad}")
        return self

    def power(self) -> "Table":
        for best in self.best.values():
            for r in best.values():
                r["power"] = J.opensta(r["net"])["power"]
        return self

    def rows(self) -> list[dict]:
        return [{"side": s, "target": t, **{k: v for k, v in r.items() if k != "net"}} for s, b in self.best.items() for t, r in sorted(b.items())]

    def __str__(self) -> str:
        sides = list(self.best)
        out = ["目标 ps  " + "".join(f"{s + '（' + str(self.tried[s]) + ' 份）':<30}" for s in sides)]
        for t in self.targets:
            row = f"{t:>7.0f}  "
            for s in sides:
                r = self.best[s].get(t)
                row += (f"{r['area']:>7.0f}" + (f" {r['power']:>6.1f}" if "power" in r else "") + f"  {r['how']:<22}" if r else f"{'—':>7}  {'':<22}")
            out.append(row)
        return "\n".join(out)

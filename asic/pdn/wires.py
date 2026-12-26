#!/usr/bin/env python3
"""两根并排的线，自己仿真：驱动单元看成一个电阻，线切成 10 段。网页上“两根线”那个部件用的是同一个算法。只用标准库。

    python3 wires.py                    和 ngspice 对 12 种情形（make wires）

和 xtalk.sp 是同一个电路，只有一处近似：晶体管换成了固定的电阻。上拉的 P 管弱，折合 R_UP；下拉的 N 管强，折合 R_DOWN。
这两个电阻和驱动单元自己的一点延迟，是拿 ngspice 的结果凑出来的；线的部分没有凑任何东西。
"""
from __future__ import annotations

import csv
import sys
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
VDD, N = 1.8, 10                                           # 伏；段数
R_UM = 0.893e-3                                            # kΩ/µm（第 2 层，线宽 0.14 µm）
R_UP, R_DOWN = 9.6, 4.4                                    # kΩ，大小为 1 的反相器上拉、下拉
C_OUT, C_IN = 1.8, 2.2                                     # fF：大小为 1 的反相器，输出端自己的电容、输入脚的电容
WAIT, RAMP = 12.0, 60.0                                    # ps：输入过一半之后多久输出开始动；输出端的“电源”用多久变过去
CG, NEAR = 0.0898, 0.32                                    # 线距 0.32 µm 时，每微米对其余一切的电容 fF
DT, SPAN = 2.0, 3200.0                                     # ps：步长，一共算多久


@lru_cache(None)
def table() -> list[tuple[float, float, float]]:
    """第 2 层：(线距, 对一边的邻居 fF/µm, 对其余一切 fF/µm)。"""
    with open(DATA / "wirecap.csv") as f:
        return [(float(r["space_um"]), float(r["rcx_couple_fF"]), float(r["rcx_rest_fF"])) for r in csv.DictReader(f) if r["layer"] == "met2"]


def per_um(gap: float) -> tuple[float, float]:
    """线距 → (两根线之间, 对其余的一切)，fF/µm。表里没有的线距，在相邻两行之间按直线取。"""
    def at(g: float, k: int) -> float:
        t = table()
        for a, b in zip(t, t[1:]):
            if g <= b[0]:
                return a[k] + (b[k] - a[k]) * (max(g, a[0]) - a[0]) / (b[0] - a[0])
        return t[-1][k]
    return at(gap, 1), CG + at(gap, 2) - at(NEAR, 2)


def edge(t: float, start: float, a: float, b: float) -> float:
    """从 a 变到 b 的直线斜坡。"""
    return a + (b - a) * min(1.0, max(0.0, (t - start) / RAMP))


def factor(m: list[list[float]]) -> list[list[float]]:
    """LU 分解，就地。矩阵对角占优，不用换行。"""
    n = len(m)
    for k in range(n):
        for i in range(k + 1, n):
            if m[i][k]:
                m[i][k] /= m[k][k]
                f = m[i][k]
                for j in range(k + 1, n):
                    m[i][j] -= f * m[k][j]
    return m


def solve(lu: list[list[float]], b: list[float]) -> list[float]:
    n, x = len(b), b[:]
    for i in range(n):
        x[i] -= sum(lu[i][j] * x[j] for j in range(i))
    for i in reversed(range(n)):
        x[i] = (x[i] - sum(lu[i][j] * x[j] for j in range(i + 1, n))) / lu[i][i]
    return x


def simulate(length: float = 500, gap: float = 0.32, kv: float = 2, ka: float = 8, v: tuple = (0, 1), a: tuple = (0, 0), skew: float = 0.0) -> tuple[list, list, list]:
    """v、a：两根线从什么变到什么（0 或 1，指线上的电平）；skew：a 比 v 晚多少皮秒。返回 (时间, v 的末端, a 的末端)，时间从 v 的输入过一半算起。"""
    cc, cg = (x * length / N for x in per_um(gap))
    r, n = R_UM * length / N, 2 * (N + 1)                  # 节点次序：v0 a0 v1 a1 … v10 a10
    g, c = [[0.0] * n for _ in range(n)], [[0.0] * n for _ in range(n)]

    def tie(m: list, i: int, j: int, x: float) -> None:
        m[i][i] += x
        m[j][j] += x
        m[i][j] -= x
        m[j][i] -= x
    for k in range(N):
        for s in (0, 1):
            tie(g, 2 * k + s, 2 * k + 2 + s, 1 / r)
            c[2 * k + 2 + s][2 * k + 2 + s] += cg
        tie(c, 2 * k + 2, 2 * k + 3, cc)
    drive = []
    for s, (size, (x, y)) in enumerate(((kv, v), (ka, a))):
        pull = size / (R_UP if y else R_DOWN)              # 1/kΩ：变到（或停在）高电平靠 P 管，低电平靠 N 管
        g[s][s] += pull
        c[s][s] += C_OUT * size
        c[2 * N + s][2 * N + s] += C_IN
        drive.append((pull, x * VDD, y * VDD, WAIT - RAMP / 2 + (skew if s else 0.0)))
    # 后向欧拉：(G + C/dt) x' = C/dt x + b(t')。kΩ × fF 正好是 ps
    lu = factor([[g[i][j] + c[i][j] / DT for j in range(n)] for i in range(n)])
    x = [VDD * (v[0] if i % 2 == 0 else a[0]) for i in range(n)]
    t0 = min(-100.0, skew - 100.0)
    ts, far_v, far_a = [t0], [x[2 * N]], [x[2 * N + 1]]
    near = [[(j, c[i][j] / DT) for j in range(n) if c[i][j]] for i in range(n)]
    for k in range(1, round((SPAN - t0) / DT) + 1):
        t = t0 + k * DT
        b = [sum(w * x[j] for j, w in row) for row in near]
        for s, (pull, p, q, start) in enumerate(drive):
            b[s] += pull * edge(t, start, p, q)
        x = solve(lu, b)
        ts.append(t)
        far_v.append(x[2 * N])
        far_a.append(x[2 * N + 1])
    return ts, far_v, far_a


def delay(ts: list, vs: list, last: bool = True) -> float | None:
    """末端最后一次穿过一半的时刻，ps。"""
    hits = [ts[k] + (VDD / 2 - vs[k]) * (ts[k + 1] - ts[k]) / (vs[k + 1] - vs[k]) for k in range(len(ts) - 1) if (vs[k] - VDD / 2) * (vs[k + 1] - VDD / 2) < 0]
    return (hits[-1] if last else hits[0]) if hits else None


def cases() -> list[tuple[str, dict, dict]]:
    """(说明, 给 simulate 的参数, 给 xtalk.sp 的参数)。"""
    out = []
    for length, kv, ka in ((250, 2, 8), (500, 2, 8), (1000, 4, 8)):
        base, sp = dict(length=length, kv=kv, ka=ka), dict(len=length, kv=kv, ka=ka)
        out += [(f"{length} µm，驱动 {kv}，邻居不动", {**base, "a": (0, 0)}, {**sp, "a0": 1.8, "a1": 1.8}), (f"{length} µm，驱动 {kv}，同向", {**base, "a": (0, 1)}, {**sp, "a0": 1.8, "a1": 0}),
                (f"{length} µm，驱动 {kv}，反向", {**base, "a": (1, 0)}, {**sp, "a0": 0, "a1": 1.8}), (f"{length} µm，驱动 {kv}，停在 1.8 V，邻居下降", {**base, "v": (1, 1), "a": (1, 0)}, {**sp, "v0": 0, "v1": 0, "a0": 0, "a1": 1.8})]
    return out


def main() -> int:
    from ng import cross, many, run
    rows = cases()
    print("  情形                                      自己算       ngspice")
    for (zh, mine, _), r in zip(rows, many(lambda c: run("xtalk.sp", c[2]), rows)):
        t, v, _ = simulate(**mine)
        if "停在" in zh:
            a, b, unit = VDD - min(v), VDD - r.meas["vmin"], "V "
            show = f"掉 {a:5.3f} V     {b:5.3f} V"
        else:
            a, b = delay(t, v), (cross(r.wave[0], r.wave[4], 0.9) - cross(r.wave[0], r.wave[3], 0.9)) * 1e12
            show = f"{a:7.1f} ps    {b:7.1f} ps"
        pad = 40 - sum(2 if ord(c) > 0x2e80 else 1 for c in zh)
        print(f"  {zh}{' ' * pad}{show}   {(a / b - 1) * 100:+4.0f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())

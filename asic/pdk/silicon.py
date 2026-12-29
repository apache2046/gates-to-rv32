"""问硅片：同样的两个管子到底差多少，5 V 的管子到底多大电流。只用标准库，数据在 data/ 里，来历见 data/SOURCE.txt。

    python3 silicon.py match        并排的一对一对的管子，差多少毫伏；和两套模型比
    python3 silicon.py wide         5 V 的管子，几种宽度各多少毫安；和手册比

测试芯片上有专门量失配的结构：两个管子并排，源极、栅极、衬底共用，漏极各有各的引脚。漏极 0.1 V，扫栅极，两条曲线错开多少，
就是这一对差多少。样本很少：每种大小只有一到八对，都来自一两片芯片。
"""
from __future__ import annotations

import csv
import math
import sys

from kit import DATA, table

MODELS = ((27, "最早的模型"), (53, "连续的模型"))                        # 最小的 nfet_01v8，两套模型各抽 200 次的 σ，mV，见 zoo.py match


def gate(points: list[tuple[float, float]], amp: float) -> float:
    """电流到 amp 的时候，栅极是多少伏。关着的那一段电流按指数涨，所以在对数上插值；从大往小找，开头几点只有噪声。"""
    p = sorted((abs(v), abs(i)) for v, i in points)
    for (v0, i0), (v1, i1) in reversed(list(zip(p, p[1:]))):
        if i0 <= amp < i1:
            return v0 + (v1 - v0) * math.log(amp / i0) / math.log(i1 / i0)
    return math.nan


def pairs(per_square: float = 1e-7) -> list[tuple[str, float, float, str, float]]:
    """[(哪一种, W, L, 哪个结构的哪两个引脚, 差多少 V)]"""
    dev: dict = {}
    for r in csv.DictReader(open(DATA / "matched_pairs.csv")):
        dev.setdefault((r["module"], int(r["pin"])), (r["device"], float(r["w"]), float(r["l"]), r["mark"], []))[4].append((float(r["vg"]), float(r["id"])))
    out = []
    for (mod, pin), (name, w, length, mark, pts) in sorted(dev.items()):
        other = dev.get((mod, pin + 1))
        if pin % 2 and other and other[:4] == (name, w, length, mark):   # 文件名末尾的记号不一样的两个，说不准是不是同一片，不用
            amp = per_square * w / length
            out.append((name, w, length, f"{mod}: {pin},{pin + 1}", gate(pts, amp) - gate(other[4], amp)))
    return out


def sigma(diffs: list[float]) -> float:
    """两个管子的差，方差是一个管子的两倍。平均应该是 0，所以不减平均。"""
    return math.sqrt(sum(d * d for d in diffs) / 2 / len(diffs))


def smaller(got: float, true: float, n: int) -> float:
    """真正的 σ 是 true 时，n 对量出来不超过 got 的可能：n 个自由度的 χ² 分布，用级数算。"""
    a, x = n / 2, n * (got / true) ** 2 / 2
    term = total = 1 / a
    for k in range(1, 400):
        term *= x / (a + k)
        total += term
    return total * x ** a * math.exp(-x) / math.gamma(a)


def between(got: float, n: int) -> tuple[float, float]:
    """95% 的把握，真正的 σ 在哪两个数之间"""
    def solve(p):
        lo, hi = got / 5, got * 200
        for _ in range(60):
            mid = math.sqrt(lo * hi)
            lo, hi = (mid, hi) if smaller(got, mid, n) > p else (lo, mid)
        return lo
    return solve(0.975), solve(0.025)


def cmd_match() -> None:
    every = pairs()
    low = [p for p in every if "01v8" in p[0]]
    print("1.8 V 的四种管子，最小的尺寸 0.42 × 0.15 µm，一对一对的差，mV：")
    small = [p for p in low if p[1:3] == (0.42, 0.15)]
    print(table(["管子", "引脚", "差 mV"], [[p[0], p[3], f"{p[4] * 1000:+.1f}"] for p in small]))
    for what, use in (("八对放在一起", small), ("只看标准的 N 管，两对", [p for p in small if p[0] == "nfet_01v8"])):
        s, n = sigma([p[4] for p in use]) * 1000, len(use)
        a, b = between(s, n)
        print(f"{what}：一个管子的 σ 是 {s:.1f} mV，95% 的把握在 {a:.0f} 和 {b:.0f} 之间")
        for true, who in MODELS:
            print(f"    {who}说 {true} mV。真是这样的话，量出来这么小的可能是 {100 * smaller(s, true, n):.2g}%")
    print("大小不同的，一个管子的 σ：")
    rows = []
    for size in sorted({p[1:3] for p in low}, key=lambda x: x[0] * x[1]):
        use = [p[4] for p in low if p[1:3] == size]
        lo, hi = between(sigma(use) * 1000, len(use))
        rows.append([f"{size[0]:g} × {size[1]:g}", f"{size[0] * size[1]:.3f}", str(len(use)), f"{sigma(use) * 1000:.1f}", f"{lo:.1f} – {hi:.0f}", f"{3.356 / math.sqrt(size[0] * size[1]):.1f}"])
    print(table(["W × L µm", "面积 µm²", "几对", "σ mV", "95% 在", "3.356 ÷ √面积"], rows))
    for name in ("nfet_g5v0d10v5", "pfet_g5v0d10v5"):
        use = [p[4] for p in every if p[0] == name]
        print(f"{name} 0.42 × 0.5，{len(use)} 对：{sigma(use) * 1000:.1f} mV")


def currents() -> dict:
    """{(哪一种, W): [每一只的电流 A]}，栅极、漏极都是 5 V，L = 0.5 µm"""
    out: dict = {}
    for r in csv.DictReader(open(DATA / "fets_5v.csv")):
        if abs(abs(float(r["vd"])) - 5) < 1e-6:
            out.setdefault((r["device"], float(r["w"])), []).append(abs(float(r["id"])))
    return out


def cmd_wide() -> None:
    print("L = 0.5 µm，栅极和漏极都是 5 V，硅片上量到的：")
    rows = [[n, f"{w:g}", str(len(v)), " – ".join(dict.fromkeys(f"{x * 1e3:.2f}" for x in (min(v), max(v)))), f"{sum(v) / len(v) / w * 1e6:.0f}"] for (n, w), v in sorted(currents().items())]
    print(table(["管子", "W µm", "几只", "mA", "每 µm 多少 µA"], rows))
    print("手册的测试表，写着 7/0.50：N 管 12.1 mA，P 管 6.83 mA")


if __name__ == "__main__":
    a = sys.argv[1:] or ["match"]
    if a[0] not in ("match", "wide"):
        sys.exit(__doc__)
    {"match": cmd_match, "wide": cmd_wide}[a[0]]()

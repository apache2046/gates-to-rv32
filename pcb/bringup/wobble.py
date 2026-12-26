"""时好时坏的毛病：修完以后，连着好几次，才可以说修好了？

    python3 wobble.py                     坏的机会是几分之一，要连着好多少次
    python3 wobble.py --fail 2 --runs 10  修之前试了 10 次，坏了 2 次
    python3 wobble.py --dice 1            掷骰子验证：没有修好的板子，有多少次混过去
没有修好的板子，每次有 p 的机会坏。连着 n 次都好，机会是 (1 − p)^n。它小于 5 %，才能说“这不像没有修好的样子”。
"""
import math
import random

from show import answer, option, table

DOUBT = 0.05


def needed(p, doubt=DOUBT):
    """连着好几次，没有修好的板子混过去的机会才不到 doubt。"""
    return math.ceil(math.log(doubt) / math.log(1 - p))


def least_rate(fail, runs, doubt=DOUBT):
    """试了 runs 次坏了 fail 次，真正的机会最低可能是多少：再低，坏这么多次的机会就不到 doubt 了。"""
    lo, hi = 0.0, fail / runs
    for _ in range(60):
        p = (lo + hi) / 2
        many = 1 - sum(math.comb(runs, k) * p ** k * (1 - p) ** (runs - k) for k in range(fail))
        lo, hi = (p, hi) if many < doubt else (lo, p)
    return lo


def dice(p, n, boards=20000, seed=1):
    """两万块没有修好的板子，每块试 n 次，几成一次也没有坏。"""
    r = random.Random(seed)
    return sum(all(r.random() >= p for _ in range(n)) for _ in range(boards)) / boards


def main():
    if option("runs", 0):
        fail, runs = int(option("fail", 2)), int(option("runs", 10))
        p = fail / runs
        low = least_rate(fail, runs)
        if not answer({"p": p, "low": low, "need": needed(p), "safe": needed(low)}):
            print(f"  坏了 {fail} / {runs}：照 {p:.0%} 算，修完要连着好 {needed(p)} 次")
            print(f"  可是只试了 {runs} 次，真正的机会可能低到 {low:.1%}：稳妥的话要 {needed(low)} 次")
        return
    rows = [(k, needed(1 / k), 3 * k) for k in (2, 5, 10, 20, 50, 100)]
    if option("dice", 0):
        got = [(f"1/{k}", n, f"{dice(1 / k, n):.1%}") for k, n, _ in rows[:4]]
        if not answer(got):
            table(("坏的机会", "试几次", "两万块没有修好的板子，混过去的"), got)
        return
    if not answer(rows):
        table(("修之前，几次坏一次", "修之后，要连着好几次", "口诀：乘 3"), rows, left=())


if __name__ == "__main__":
    main()

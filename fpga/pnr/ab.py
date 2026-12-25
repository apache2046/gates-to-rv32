"""改动前跑几颗种子，改动后跑几颗种子：差别是真的，还是运气？只用 Python 自带的库。

    python3 ab.py 47.5 46.1 48.0 47.2 -- 49.9 48.7 50.2 49.0       直接给两组数，-- 前面是改动之前
    python3 ab.py --power uart dff                                  要看出这么大的差别，得跑几颗种子
    python3 ab.py --runs uart dff -n 40                         用 runs.py 存下的结果

做两件事：
  置换检验    假设改动没有作用，两组数只是同一堆数随便分成两份。把它们混在一起重分几万次，数一数随手一分就有这么大差距的占多少，这就是 p。
  自助法      从每组里有放回地重抽，看中位数的差会晃到多大，给出一个九成把握的范围。
"""
import argparse
import itertools
import json
import math
import random
import subprocess
import sys
from pathlib import Path
from statistics import median


def permutation(a: list[float], b: list[float], rounds: int = 20000) -> float:
    """双侧 p 值，比的是平均数的差。组合不多就全部列出来，太多就抽样"""
    pool, n, want = a + b, len(a), abs(sum(b) / len(b) - sum(a) / len(a))
    total = sum(pool)

    def gap(pick) -> float:
        s = sum(pick)
        return abs((total - s) / len(b) - s / n)
    if math.comb(len(pool), n) <= max(1000, 10 * rounds):
        hits = [gap([pool[i] for i in c]) >= want - 1e-9 for c in itertools.combinations(range(len(pool)), n)]
        return sum(hits) / len(hits)
    rng = random.Random(1)
    return (1 + sum(gap(rng.sample(pool, n)) >= want - 1e-9 for _ in range(rounds))) / (rounds + 1)


def bootstrap(a: list[float], b: list[float], rounds: int = 20000) -> tuple[float, float]:
    """中位数之差（占改动前的百分之几）的 90% 区间"""
    rng = random.Random(2)
    d = sorted(100 * (median(rng.choices(b, k=len(b))) / median(rng.choices(a, k=len(a))) - 1) for _ in range(rounds))
    return d[rounds // 20], d[-rounds // 20]


def lucky(a: list[float], b: list[float], k: int) -> float:
    """各跑 k 颗、各挑最好的一颗来比，判断错方向的机会"""
    better = median(b) >= median(a)
    rng = random.Random(3)
    n = 20000
    return sum((max(rng.choices(b, k=k)) >= max(rng.choices(a, k=k))) != better for _ in range(n)) / n


def compare(a: list[float], b: list[float]) -> dict:
    p, (lo, hi) = permutation(a, b), bootstrap(a, b)
    gain = 100 * (median(b) / median(a) - 1)
    verdict = "分不出来：差别和换颗种子差不多" if p >= 0.05 else ("真的快了" if gain > 0 else "真的慢了")
    return {"median": [median(a), median(b)], "gain": gain, "p": p, "lo": lo, "hi": hi, "verdict": verdict}


def power(a: list[float], b: list[float], n: int, trials: int = 400) -> float:
    """每边只跑 n 颗种子（从已有的里面抽），有多大机会看得出来（p < 0.05，而且方向对）"""
    rng, right, hit = random.Random(n), median(b) >= median(a), 0
    for _ in range(trials):
        x, y = rng.sample(a, n), rng.sample(b, n)
        hit += permutation(x, y, 400) < 0.05 and (sum(y) >= sum(x)) == right
    return hit / trials


def load(names: list[str], n: int = 0) -> dict:
    cmd = [sys.executable, "-B", str(Path(__file__).with_name("runs.py")), "json", *names] + (["-n", str(n)] if n else [])
    return json.loads(subprocess.run(cmd, check=True, capture_output=True, text=True).stdout.splitlines()[-1])


if __name__ == "__main__":
    if "--power" in sys.argv:
        x, y = sys.argv[-2:]
        d = load([x, y])
        a, b = d[x]["fmax"], d[y]["fmax"]
        print(f"{d[x]['text']} → {d[y]['text']}：真正的差别大约 {100 * (median(b) / median(a) - 1):+.1f}%")
        for n in (3, 5, 8, 12, 16, 24):
            print(f"每边 {n:2d} 颗种子：{100 * power(a, b, n):3.0f}% 的机会看得出来")
        sys.exit(0)
    if "--runs" in sys.argv:
        ap = argparse.ArgumentParser()
        ap.add_argument("--runs", nargs=2)
        ap.add_argument("-n", type=int, default=0)
        o = ap.parse_args()
        d = load(o.runs, o.n)
        a, b = (d[n]["fmax"] for n in o.runs)
        print(f"之前：{d[o.runs[0]]['text']}\n之后：{d[o.runs[1]]['text']}")
        if d[o.runs[0]]["net"] and d[o.runs[0]]["net"] == d[o.runs[1]]["net"]:
            print("注意：两个版本综合出来是同一份网表。电路一点没有变，下面比的是它自己" + ("，每颗种子的结果也完全相同" if a == b else ""))
    elif "--" in sys.argv:
        i = sys.argv.index("--")
        a, b = [float(x) for x in sys.argv[1:i]], [float(x) for x in sys.argv[i + 1:]]
    else:
        sys.exit(__doc__)
    r = compare(a, b)
    print(f"中位数 {r['median'][0]:.1f} → {r['median'][1]:.1f} MHz，{r['gain']:+.1f}%；九成把握在 {r['lo']:+.1f}% 到 {r['hi']:+.1f}% 之间")
    print(f"p = {r['p']:.4f}：要是改动没有作用，随手分组就有这么大差距的机会是 {100 * r['p']:.1f}%")
    print(f"各 {len(a)} 颗和 {len(b)} 颗种子。结论：{r['verdict']}")
    print(f"要是每边只跑 1 颗就下结论，判断错的机会是 {100 * lucky(a, b, 1):.0f}%")

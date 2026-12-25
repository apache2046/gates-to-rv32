#!/usr/bin/env python3
"""训练一个认手写数字的两层网络，只用 Python 标准库。结果是浮点数的权重，存进 data/float.json。

    python3 -B train.py                 下载数据（第一次），训练，存下权重。用一样的种子，结果每次都一样
    python3 -B train.py --epochs 3      少训练几遍，看看差多少；这时不存

网络：64 个像素 → 32 个隐藏单元（ReLU）→ 10 个分数，分数最高的那个就是答案。

数据：Optical Recognition of Handwritten Digits，作者 E. Alpaydin 和 C. Kaynak，UCI Machine Learning Repository，1998，
      https://doi.org/10.24432/C50P49，许可证 CC BY 4.0。一共 43 个人写的 5620 个数字：30 个人的 3823 个用来训练，
      另外 13 个人的 1797 个用来考试。原图是 32 × 32 的黑白点阵，分成 8 × 8 块，每块数出有几个黑点，就是 0 – 16 的 64 个数。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
import time
import urllib.request
from operator import mul
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE.parents[1] / ".tools" / "optdigits"            # 下载的东西都放在课程目录的 .tools/ 里
URL = "https://archive.ics.uci.edu/ml/machine-learning-databases/optdigits/"
FILES = {"optdigits.tra": "e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd",
         "optdigits.tes": "6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8"}
HIDDEN = 32


def samples(name: str) -> list[tuple[list[int], int]]:
    """[(64 个像素, 是几)]。文件里一行一个数字：64 个像素，最后是答案"""
    path = CACHE / name
    if not path.exists():
        print("下载", URL + name)
        CACHE.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(URL + name, headers={"User-Agent": "svlab-setup"})
        with urllib.request.urlopen(req, timeout=120) as r:
            path.write_bytes(r.read())
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != FILES[name]:
        sys.exit(f"{path} 的内容和写这一章时的不一样（校验和对不上），删掉它再试一次")
    rows = [[int(v) for v in line.split(",")] for line in data.decode("ascii").split()]
    return [(r[:64], r[64]) for r in rows]


def dot(a: list[float], b: list[float]) -> float:
    return sum(map(mul, a, b))


def forward(net: dict, x: list[float]) -> tuple[list[float], list[float]]:
    """(隐藏层的 32 个数, 10 个分数)"""
    h = [max(0.0, b + dot(w, x)) for w, b in zip(net["w1"], net["b1"])]
    return h, [b + dot(w, h) for w, b in zip(net["w2"], net["b2"])]


def learn(net: dict, x: list[float], label: int, rate: float) -> None:
    """看一个样本，把每个权重往“让答案更对”的方向挪一点点（随机梯度下降）"""
    h, score = forward(net, x)
    top = max(score)
    e = [math.exp(s - top) for s in score]                  # softmax：把分数变成概率
    total = sum(e)
    d2 = [v / total - (i == label) for i, v in enumerate(e)]                                    # 每个分数偏高了多少
    d1 = [dot(d2, [row[k] for row in net["w2"]]) if h[k] > 0 else 0.0 for k in range(HIDDEN)]   # 传回隐藏层
    for w, b, d, src in (("w2", "b2", d2, h), ("w1", "b1", d1, x)):
        for i, g in enumerate(d):
            if g:
                step = rate * g
                net[w][i] = [p - step * v for p, v in zip(net[w][i], src)]
                net[b][i] -= step


def accuracy(net: dict, data: list[tuple[list[float], int]]) -> float:
    good = 0
    for x, label in data:
        score = forward(net, x)[1]
        good += score.index(max(score)) == label
    return good / len(data)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    train, test = ([([v / 16 for v in x], y) for x, y in samples(f)] for f in FILES)              # 像素换成 0 – 1
    rng = random.Random(a.seed)
    net = {"w1": [[rng.gauss(0, 0.15) for _ in range(64)] for _ in range(HIDDEN)], "b1": [0.0] * HIDDEN,
           "w2": [[rng.gauss(0, 0.15) for _ in range(HIDDEN)] for _ in range(10)], "b2": [0.0] * 10}
    t0 = time.time()
    for epoch in range(a.epochs):                            # 把全部样本看一遍，叫一个 epoch
        rng.shuffle(train)
        for x, y in train:
            learn(net, x, y, 0.03 * 0.9 ** epoch)            # 一步比一步小
        if epoch in (0, 1, 4) or epoch % 10 == 9 or epoch == a.epochs - 1:
            print(f"第 {epoch + 1:2} 遍：训练集 {accuracy(net, train):.2%}，测试集 {accuracy(net, test):.2%}")
    print(f"用了 {time.time() - t0:.0f} 秒", file=sys.stderr)
    if a.epochs == 30:
        out = HERE / "data" / "float.json"
        out.write_text(json.dumps({k: [[round(v, 5) for v in r] for r in m] if k[0] == "w" else [round(v, 5) for v in m] for k, m in net.items()}) + "\n")
        print("权重存进", out.relative_to(HERE))
    return 0


if __name__ == "__main__":
    sys.exit(main())

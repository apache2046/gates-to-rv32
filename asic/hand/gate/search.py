"""在前缀网络里找：不从书上挑一棵树，让程序对着真实的延迟表自己改。

    python3 search.py 1200 --start bk --rounds 20000 --seed 1        给 32 位加法器找一个 1200 ps 以内最小的
    python3 search.py list                                           找到过的都列出来

干活的是 trees.cpp：每一步随便改一处（加、减、挪一个节点，换一个节点的极性，换一位半和的做法），重搭，粗调，变小就留下。
网络用“有哪些节点”来表示、加减节点再补合法，这个想法来自 PrefixRL（Roy 等，2021）；它用强化学习，这里用退火。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import adders as A  # noqa: E402
import cellnet as C  # noqa: E402
import prefix as P  # noqa: E402
import tune as T  # noqa: E402

OUT = HERE / "build" / "search"
KINDS = ("a21oi", "o21ai", "a21o", "o21a", "nand2", "nor2", "and2", "or2", "inv", "xor2", "xnor2", "buf")


def find(build, start, target: float, rounds: int = 10000, steps: int = 400, seed: int = 1, hot: float = 12.0, cold: float = 0.8, pol: dict | None = None, early: dict | None = None, **k) -> dict:
    """build(nodes, pol=…, half=…, carry=…) → cellnet 的 Net，进位网络用 carry 那个类来搭。start：节点。early：{端口: ps}，这个端口整个早到多少。k：交给 tune.Problem。"""
    net = build(start, carry=P.Open)
    hole, m = net.open, net.module()
    if early:
        k["arrive"] = {**(k.get("arrive") or {}), **{b: -x for p, x in early.items() for b in m["ports"][p]["bits"]}}
    p = T.Problem(m, seed=seed, more=KINDS, spare=700, bufs=False, **k)
    at = {i: q for q, i in enumerate(p.names)}
    fam = " ".join(str(p.bases.index(x)) for x in KINDS)
    leaf = "\n".join(f"{p.num[g]} {gp} {p.num[q] if q is not None and q in p.num else -1} {qp}" for g, gp, q, qp in hole.leaf)
    holes = " ".join(str(p.num.get(hole.hole.get(i), -1)) for i in range(hole.n))
    halves = [(at[f"h{i}"], at[f"s{i}"], p.num[hole.leaf[i][0]], p.num[hole.leaf[i][2]]) for i in range(1, hole.n)
              if f"h{i}" in at and f"s{i}" in at and C.INFO[m["cells"][f"h{i}"]["type"]]["base"] in ("o21ai", "a21oi") and hole.leaf[i][2] in p.num]
    nodes = sorted(x for x in start if x[0] != x[1])
    text = f"{hole.n} {fam}\n{leaf}\n{holes}\n{len(halves)} " + " ".join(f"{a} {b} {c} {d}" for a, b, c, d in halves) + f"\n{len(nodes)} " \
        + " ".join(f"{i} {j} {(pol or {}).get((i, j), -1 if not pol else 0)}" for i, j in nodes) + f"\n{target / 1000} {rounds} {steps} {hot} {cold}\n"
    out = p.run("trees", text)
    w = out[0].split()
    k = next(i for i, x in enumerate(out) if x.startswith("net "))
    got = [tuple(map(int, x.split())) for x in out[1:k] if x and x[0].isdigit()]
    size = int(out[k].split()[1])
    half = "g" + next((x[5:] for x in out if x.startswith("half ")), "")
    return {"target": target, "delay": 1000 * float(w[1]), "area": float(w[2]), "nodes": [[i, j] for i, j, _ in got], "pol": [[i, j, q] for i, j, q in got], "half": half, "seed": seed, "kept": int(w[4]), "net": p.rebuild(out[k + 1:k + 1 + size], out[k + 1 + size])}


def unpack(r: dict, n: int = 32) -> dict:
    """存下来的一份 → 搭加法器要的参数。"""
    return {"nodes": frozenset(map(tuple, r["nodes"])) | {(i, i) for i in range(n)}, "pol": {(i, j): q for i, j, q in r["pol"]}, "half": r["half"]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target", help="目标延迟，ps；或者 list")
    ap.add_argument("--start", default="bk")
    ap.add_argument("--rounds", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    if a.target == "list":
        for f in sorted(OUT.glob("*.json"), key=lambda f: float(f.name.split("_")[0])):
            r = json.loads(f.read_text(encoding="utf-8"))
            nodes = unpack(r)["nodes"]
            print(f"{f.stem:<24}{r['area']:>8.0f} µm² {r['delay']:>7.0f} ps  {len(nodes) - 32} 个节点，{P.depth(nodes, 32)} 级")
        return 0
    os.nice(10)
    r = find(lambda nodes, **k: A.tree_net(nodes, 32, **k), P.named(a.start, 32), float(a.target), a.rounds, seed=a.seed)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{a.target}_{a.start}_{a.seed}.json").write_text(json.dumps(r), encoding="utf-8")
    nodes = unpack(r)["nodes"]
    print(f"{a.start} 出发，{a.rounds} 轮：{r['area']:.0f} µm²，{r['delay']:.0f} ps，{len(nodes) - 32} 个节点，{P.depth(nodes, 32)} 级")
    return 0


if __name__ == "__main__":
    sys.exit(main())

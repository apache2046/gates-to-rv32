"""一根线大约多重：从布好线的版图里提取出来的 SPEF，按“接了几个输入”分组求平均，再拟合成 电容 = 常数 + 每个输入一份。

    python3 wirecap.py ../build/pnr/<名字> …          tune.py 的 wire 参数就用这两个数（fF）
"""
from __future__ import annotations

import re
import sys
from pathlib import Path


def nets(folder: Path) -> list[tuple[int, float]]:
    """[(这根线接了几个输入, 线电容 fF)]。端口也算一个输入。电源和时钟不在里面。"""
    text = (folder / "net.spef").read_text(encoding="utf-8")
    unit = float(re.search(r"\*C_UNIT\s+([\d.]+)\s+(\w)F", text)[1]) * {"P": 1000, "F": 1}[re.search(r"\*C_UNIT\s+[\d.]+\s+(\w)F", text)[1]]
    out = []
    for head, body in re.findall(r"\*D_NET\s+\S+\s+([\d.eE+-]+)\s*\n(.*?)\*END", text, re.S):
        conn = re.search(r"\*CONN(.*?)(?:\*CAP|\*RES|$)", body, re.S)[1]
        sinks = len(re.findall(r"^\*I \S+ I", conn, re.M)) + len(re.findall(r"^\*P \S+ O", conn, re.M))
        if sinks:
            out.append((sinks, float(head) * unit))
    return out


def fit(rows: list[tuple[int, float]]) -> tuple[float, float]:
    """最小二乘：电容 = a + b × 输入个数。"""
    n, sx, sy = len(rows), sum(x for x, _ in rows), sum(y for _, y in rows)
    sxx, sxy = sum(x * x for x, _ in rows), sum(x * y for x, y in rows)
    b = (n * sxy - sx * sy) / (n * sxx - sx * sx)
    return (sy - b * sx) / n, b


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for f in map(Path, sys.argv[1:]):
        r = nets(f)
        a, b = fit(r)
        by = {k: [c for s, c in r if s == k] for k in (1, 2, 3, 4)}
        print(f"{f.name:<44}{len(r):>5} 根线，平均 {sum(c for _, c in r) / len(r):.2f} fF；拟合 {a:.2f} + {b:.2f} × 输入个数；" + "，".join(f"{k} 个 {sum(v) / len(v):.2f}" for k, v in by.items() if v))

"""把求解器给的反例（.vcd）打印成一张表，每一行是一步。

    python3 -B cex.py 反例.vcd 信号=标题[:格式] …        信号可以带层次，例如 gold.y；格式 d 十进制、b 二进制、h 十六进制（默认）
    python3 -B cex.py 反例.vcd                          不写信号：列出文件里有哪些信号
"""
from __future__ import annotations

import re
import sys
from pathlib import Path


def read(path: str) -> tuple[dict[str, str], dict[str, list[tuple[int, str]]]]:
    """返回 {带层次的名字: 代号} 和 {代号: [(时刻, 二进制值), …]}"""
    names, vals, scope, now = {}, {}, [], 0
    for ln in Path(path).read_text().split("\n"):
        t = ln.split()
        if not t:
            continue
        if t[0] == "$scope":
            scope.append(t[2])
        elif t[0] == "$upscope":
            scope.pop()
        elif t[0] == "$var":
            names[".".join(scope[1:] + [t[4]])] = t[3]
        elif t[0][0] == "#":
            now = int(t[0][1:])
        elif t[0][0] in "bB":
            vals.setdefault(t[1], []).append((now, t[0][1:]))
        elif re.match(r"^[01xz]\S+$", t[0]):
            vals.setdefault(t[0][1:], []).append((now, t[0][0]))
    return names, vals


def show(v: str, fmt: str) -> str:
    if "x" in v or "z" in v:
        return v if fmt == "b" else "x"
    n = int(v, 2)
    return str(n) if fmt == "d" else v if fmt == "b" else f"{n:0{(len(v) + 3) // 4}x}"


def main() -> int:
    names, vals = read(sys.argv[1])
    if len(sys.argv) == 2:
        print("\n".join(sorted(names)))
        return 0
    cols = []
    for a in sys.argv[2:]:
        m = re.match(r"(.+?)=(.+?)(?::([dbh]))?$", a)
        hit = [n for n in names if n == m.group(1) or n.endswith("." + m.group(1))]
        if not hit:
            print(f"没有信号 {m.group(1)}")
            return 1
        cols.append((m.group(2), m.group(3) or "h", vals.get(names[min(hit, key=len)], [])))
    steps = [t for t, _ in vals[names["smt_step"]]][:-1]      # 最后一个只是波形的结尾，不是一步
    body = []
    for i, t0 in enumerate(steps):
        body.append([str(i)] + [show(next((v for t, v in reversed(vs) if t <= t0), "x"), fmt) for _, fmt, vs in cols])
    head = ["第几步"] + [c[0] for c in cols]
    if len(body) == 1:                                       # 纯组合逻辑：只有一步，不用编号
        head, body = head[1:], [body[0][1:]]

    def wide(s: str) -> int:
        return sum(2 if ord(c) > 0x2E7F else 1 for c in s)
    w = [max(wide(r[k]) for r in [head] + body) for k in range(len(head))]
    for r in [head] + body:
        print("  ".join(" " * (w[k] - wide(x)) + x for k, x in enumerate(r)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""把几列字对齐了打印：中文字占两格。本目录的程序都用它。"""
from __future__ import annotations

import unicodedata


def width(s: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def table(head: list[str], rows: list[list], left: int = 1) -> str:
    """前 left 列靠左，其余靠右。None 印成一个短横。"""
    body = [["-" if v is None else str(v) for v in r] for r in rows]
    w = [max(width(r[i]) for r in [head, *body]) for i in range(len(head))]
    out = []
    for r in [head, *body]:
        out.append("  ".join(v + " " * (w[i] - width(v)) if i < left else " " * (w[i] - width(v)) + v for i, v in enumerate(r)).rstrip())
    return "\n".join(out)

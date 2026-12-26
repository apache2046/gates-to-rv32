"""让导出的文件“定下来”：同样的描述，每次生成的文件一个字节也不差。

KiCad 在每个文件里都写上当时的时间，网表里还写着文件在你电脑上的完整路径。两样都和电路无关，
却让每次重做的文件都“变了”，也不该跟着文件一起公开。这里把时间换成描述里写的日期，路径只留文件名。
"""
from __future__ import annotations

import re
from pathlib import Path

from .sexp import dumps, loads

BIG = 1_500_000                                        # 板文件大过这么多字节，就不留铺铜的结果
STAMP = r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:[+-]\d\d:\d\d|Z)?"
TEXT = {".net", ".gbrjob", ".drl", ".d356", ".txt", ".svg", ".csv",
        ".gtl", ".gbl", ".gts", ".gbs", ".gto", ".gbo", ".gtp", ".gbp", ".gm1", ".g1", ".g2"}
LEAK = re.compile(r"/Users/|/home/|/Volumes/|[A-Z]:\\\\?Users")


def slim(pcb: Path) -> None:
    """大板的文件，三分之二是铺铜的结果：铜皮绕开每个焊盘、每根线以后的边界。它随时算得出来，不留。
    在 KiCad 里打开以后按一下 B，铜皮就又铺满了。"""
    if pcb.stat().st_size > BIG:
        n = loads(pcb.read_text(encoding="utf-8"))
        for z in n:
            if isinstance(z, list) and z[0] == "zone":
                z[:] = [k for k in z if not (isinstance(k, list) and k[0] == "filled_polygon")]
        pcb.write_text(dumps(n) + "\n", encoding="utf-8")


def settle(f: Path, date: str) -> None:
    """就地改一个文件。date 形如 2026-12-26。"""
    if f.suffix not in TEXT:
        return
    old = f.read_text(encoding="utf-8")
    new = re.sub(STAMP, f"{date}T00:00:00", old)
    new = re.sub(r"(?m)^- Date: .*$", f"- Date: {date}", new)               # 统计文件里的写法
    new = re.sub(r'\(source "[^"]*?([^/\\"]+)"\)', r'(source "\1")', new)    # 网表里的路径
    if LEAK.search(new):
        raise ValueError(f"{f.name} 里还有这台电脑上的路径")
    if new != old:
        f.write_text(new, encoding="utf-8")

"""读钻孔文件（Excellon 格式）：先是一张钻头表，然后是“换哪支钻头、在哪里钻”。"""
from __future__ import annotations

import math
import re


def read(text: str) -> list[tuple[float, float, float]]:
    """返回 [(x, y, 直径), …]，单位都换成毫米。"""
    unit, size, now, hits = None, {}, None, []
    for line in text.split("\n"):
        line = line.split(";")[0].strip()                                 # ; 后面是注释
        if line in ("METRIC", "INCH"):
            unit = 1.0 if line == "METRIC" else 25.4
        elif re.fullmatch(r"T\d+C[\d.]+", line):                          # T1C0.300：1 号钻头，直径 0.3
            tool, d = line[1:].split("C")
            size[int(tool)] = float(d) * unit
        elif re.fullmatch(r"T\d+", line):                                 # T1：换上 1 号钻头
            now = size.get(int(line[1:]))
        elif line.startswith("X"):                                        # X15.4Y16.1：在这里钻一个孔
            at = [float(v) * unit for v in re.findall(r"[XY]([-\d.]+)", line)]
            x, y, x2, y2 = (at + at)[:4]                                  # X2.9Y47.3G85X2.3Y47.3：长圆孔，从这里一个挨一个钻到那里
            n = math.ceil(math.dist((x, y), (x2, y2)) / (now / 2) - 1e-6) if len(at) == 4 else 0
            hits += [(x + (x2 - x) * k / max(n, 1), y + (y2 - y) * k / max(n, 1), now) for k in range(n + 1)]
    return hits

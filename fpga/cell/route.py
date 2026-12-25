"""把一根信号走过的路一段一段打印出来。

    python3 route.py build/route.json "step[9]"             从起点到第一个终点
    python3 route.py build/route.json "step[9]" --json      给网页画图用
"""
import json
import re
import sys
from pathlib import Path

WHAT = [(r"sp12_h|span12_horz", "横的长线，跨 12 格"), (r"sp12_v|span12_vert", "竖的长线，跨 12 格"), (r"sp4_h|span4_horz", "横线，跨 4 格"), (r"sp4_v|span4_vert", "竖线，跨 4 格"),
        (r"local_g", "这一格的本地线"), (r"glb", "全局线"), (r"in_\d_lut", "查找表的输入"), (r"lutff_\d:in|in_\d", "接到单元的输入脚"), (r"D_IN|:out|O$", "起点")]


def path(net: dict) -> list[dict]:
    """从离起点最远的那根线倒着往回走，得到一条完整的路"""
    w = net["wires"]

    def back(name: str) -> list[dict]:
        r = [w[name]]
        while r[-1]["from"]:
            r.append(w[r[-1]["from"]])
        return r[::-1]
    return max((back(n) for n in w), key=len)


def main() -> int:
    d = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    name = next((n for n in d if n.split("$")[0] == sys.argv[2]), None)
    if not name:
        sys.exit(f"没有叫 {sys.argv[2]} 的信号")
    steps, total = path(d[name]), 0.0
    if "--json" in sys.argv:
        print(json.dumps({"net": sys.argv[2], "driver": d[name]["driver"], "sink": d[name]["sinks"][0], "steps": steps}))
        return 0
    print(f"{sys.argv[2]}：从 {d[name]['driver']} 到 {d[name]['sinks'][0][0]}")
    for s in steps[1:-1]:
        total += s["ns"] / 1000                                       # 工具里的单位是皮秒
        short = s["wire"].split("/", 2)[-1]
        what = next((t for rx, t in WHAT if re.search(rx, short)), "")
        where = f"第 {s['y'][1]} – {s['y'][0]} 行" if s["y"][1] - s["y"][0] > 1 else f"第 {s['x'][0]} – {s['x'][1]} 列" if s["x"][1] - s["x"][0] > 1 else f"格子 ({s['x'][0]}, {s['y'][0]})"
        print(f"  +{s['ns'] / 1000:.2f}  {total:5.2f} ns  {short:<13} {where}，{what}")
    print(f"一共 {len(steps) - 2} 段线，每换一段穿过一个开关，{total:.2f} ns")
    return 0


if __name__ == "__main__":
    sys.exit(main())

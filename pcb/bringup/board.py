"""一块板：有哪些器件，哪几只脚该连在一起，焊盘在哪里。全部读自 pcb/flow 和 pcb/g1 做好的文件，这里一个数也不写。

    load("count4")     按一下加一的小板        load("g1")     书里的小电脑
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FLOW = HERE.parent / "flow"
OUT = {"count4": FLOW / "out" / "count4", "g1": HERE.parent / "g1" / "out"}
sys.path.append(str(FLOW))
from lib import netlist  # noqa: E402  只用它读文件的那几行，不需要 KiCad

UNIT = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "": 1.0, "k": 1e3, "M": 1e6}


def number(text):
    """10k -> 10000，4.7u -> 4.7e-6；看不懂的是 None。"""
    m = re.match(r"(\d+(?:\.\d+)?)([pnukM]?)", text)
    return float(m[1]) * UNIT[m[2]] if m else None


def order(name):
    """R2 排在 R10 前面，U2.9 排在 U2.16 前面。"""
    return [(0, int(t), "") if t.isdigit() else (1, 0, t) for t in re.findall(r"\d+|\D+", name)]


class Part:
    def __init__(self, ref, value, shape, pins):
        self.ref, self.value, self.shape = ref, value, shape        # shape：封装
        self.pins = pins                                            # {脚号: 网络}，空着的脚不在里面
        self.kind = re.match(r"[A-Z]+", ref)[0]                     # R 电阻，C 电容，U 芯片……
        self.size = number(value)


class Board:
    def __init__(self, name, parts, data):
        self.name, self.parts = name, parts
        self.size, self.pads, self.data = data["size"], data["pads"], data
        self.nets = {}
        for ref in sorted(parts, key=order):
            for n in sorted(parts[ref].pins, key=order):
                self.nets.setdefault(parts[ref].pins[n], []).append(f"{ref}.{n}")

    def net(self, pin):
        """U2.16 -> +3V3；这只脚哪里也不接，是空字符串。"""
        ref, n = pin.split(".")
        return self.parts[ref].pins.get(n, "")

    def boxes(self):
        """正面的焊盘：[(脚, 左, 上, 右, 下)]，毫米。"""
        out = []
        for p in self.pads:
            if p["side"] == "F":
                w, h = p["size"] if p["angle"] % 180 == 0 else p["size"][::-1]
                x, y = p["at"]
                out.append((f"{p['ref']}.{p['pad']}", x - w / 2, y - h / 2, x + w / 2, y + h / 2))
        return out

    def close(self, gap):
        """靠得近、网络又不同的两个焊盘：锡一多就连上了。gap 是中间那道缝，毫米。"""
        boxes, out = self.boxes(), set()
        for i, (a, ax, ay, ax2, ay2) in enumerate(boxes):
            for b, bx, by, bx2, by2 in boxes[i + 1:]:
                dx, dy = max(bx - ax2, ax - bx2, 0), max(by - ay2, ay - by2, 0)
                if dx * dx + dy * dy <= gap * gap and self.net(a) != self.net(b):
                    out.add(tuple(sorted((a, b), key=order)))
        return sorted(out, key=lambda p: (order(p[0]), order(p[1])))


def load(name):
    if name not in OUT:
        sys.exit(f"没有 {name} 这块板，有 {'、'.join(OUT)}")
    comps, nets = netlist.read(OUT[name] / f"{name}.net")
    pins = {ref: {} for ref in comps}
    for net, ends in nets.items():
        for end in sorted(ends, key=order):
            ref, n = end.split(".", 1)
            if not net.startswith("unconnected-"):
                pins[ref][n] = netlist.plain(net)
    parts = {r: Part(r, c.value, c.footprint.split(":")[-1], pins[r]) for r, c in comps.items()}
    return Board(name, parts, json.loads((OUT[name] / "board.json").read_text(encoding="utf-8")))

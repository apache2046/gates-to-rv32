"""把一块板拆成一个个器件，再照一张摆放表拼回去。别的脚本都从这里拿板子。不需要 KiCad。

数据是 pcb/flow 做好的，或者 pcb/g1（整台电脑的板）：
    board.json      每块焊盘的形状、位置、接哪个网络
    *.kicad_pcb     每个封装占多大地方（courtyard，器件和器件之间不许重叠的外框）
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FLOW = HERE.parent / "flow"
sys.path.insert(0, str(FLOW))
from lib import board as flow  # noqa: E402
from lib import drc, ratsnest, router, walls  # noqa: E402,F401  别的脚本从这里 import
from lib.sexp import kid, kids, loads, prop  # noqa: E402


def turn(x: float, y: float, deg: float) -> tuple[float, float]:
    """绕原点逆时针转 deg 度。y 朝下，所以正弦的符号和课本上相反。"""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return x * c + y * s, -x * s + y * c


class Part:
    """一个器件。坐标从器件自己的中心算起，是没有转过的样子。"""

    def __init__(self, ref: str):
        self.ref, self.pads, self.holes, self.box = ref, [], [], (0.0, 0.0, 0.0, 0.0)

    def frame(self, at) -> tuple[float, float, float, float]:
        """摆在 at = (x, y, 角度) 时占的外框。只会转 90 度的倍数。"""
        x0, y0, x1, y1 = self.box
        (ax, ay), (bx, by) = turn(x0, y0, at[2]), turn(x1, y1, at[2])
        return at[0] + min(ax, bx), at[1] + min(ay, by), at[0] + max(ax, bx), at[1] + max(ay, by)


class Desk:
    """一块板：b 是描述（尺寸、规则、写定的位置），parts 是器件，board 是给布线器看的那一份。"""

    def __init__(self, name: str = "count4"):
        own = FLOW.parent / name / f"{name}.py"                # pcb/g1/g1.py 这样自己有目录的板
        self.b = b = flow.load(str(own) if own.exists() else name)
        self.board = json.loads((b.OUT / "board.json").read_text(encoding="utf-8"))
        self.rules = flow.rules(b)
        self.hand = {ref: (at[0], at[1], at[2] % 360) for ref, at in b.PLACE.items()}
        self.parts = {ref: Part(ref) for ref in self.hand}
        for p in self.board["pads"]:
            x, y, a = self.hand[p["ref"]]
            q = {**p, "at": turn(p["at"][0] - x, p["at"][1] - y, -a)}
            if "ring" in p:
                q["ring"] = [turn(u - x, v - y, -a) for u, v in p["ring"]]
            else:
                q["angle"] = p["angle"] - a
            self.parts[p["ref"]].pads.append(q)
        self._frames(b.OUT / f"{b.NAME}.kicad_pcb")

    def _frames(self, f: Path) -> None:
        for fp in kids(loads(f.read_text(encoding="utf-8")), "footprint"):
            ref = prop(fp, "Reference")
            pts = []
            for kind in ("fp_line", "fp_rect", "fp_poly", "fp_circle", "fp_arc"):
                for s in kids(fp, kind):
                    if kid(s, "layer")[1] == "F.CrtYd":
                        pts += [(float(p[1]), float(p[2])) for k in ("start", "mid", "end")
                                for p in kids(s, k)]
                        pts += [(float(p[1]), float(p[2])) for q in kids(s, "pts") for p in kids(q, "xy")]
            if ref in self.parts and pts:
                xs, ys = [x for x, _ in pts], [y for _, y in pts]
                self.parts[ref].box = min(xs), min(ys), max(xs), max(ys)
        for q in self.board["holes"]:                          # 孔归给离得最近的那个器件
            ref = min(self.hand, key=lambda r: math.dist(self.hand[r][:2], q["at"]))
            x, y, a = self.hand[ref]
            self.parts[ref].holes.append({**q, "at": turn(q["at"][0] - x, q["at"][1] - y, -a)})

    def build(self, place: dict) -> dict:
        """照 place = {位号: (x, y, 角度)} 重新拼一份 board.json 那样的板。"""
        pads, holes, courts = [], [], []
        for ref, part in self.parts.items():
            x, y, a = place[ref]

            def put(p, x=x, y=y, a=a):
                u, v = turn(*p, a)
                return [round(x + u, 4), round(y + v, 4)]

            for p in part.pads:
                q = {**p, "at": put(p["at"])}
                if "ring" in p:
                    q["ring"] = [put(c) for c in p["ring"]]
                else:
                    q["angle"] = (p["angle"] + a) % 360
                pads.append(q)
            holes += [{**h, "at": put(h["at"])} for h in part.holes]
            x0, y0, x1, y1 = part.frame(place[ref])
            courts.append({"ref": ref, "side": "F", "court": [[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]]})
        return {**self.board, "pads": pads, "holes": holes, "parts": courts}

    def route(self, board: dict | None = None, grid: float | None = None, planes=None, say=None,
              rounds: int = 150):
        """布线。返回 (布线器, 有没有全部布通, 结果)。"""
        b, g = self.b, grid or self.b.GRID
        walls.SLACK = router.SLACK = 0.012 * (g / 0.1) ** 2    # 斜线在两个格点之间离别人更近；格子越粗，多留一点
        w = walls.Walls(board or self.board, self.rules, b.PATTERNS,
                        b.PLANES if planes is None else planes, b.VIAS, b.WIRES, g)
        r = router.Router(w, b.HURRY, say=say or (lambda *_: None))
        ok = r.run(rounds)
        return r, ok, r.result()

    def judge(self, board: dict, res: dict) -> list[str]:
        """布线器之外的另一双眼睛：间距够不够，连没连上。"""
        return drc.judge(board, res, self.rules, self.b.PATTERNS, self.b.PLANES)


def wide(text: str, n: int) -> str:
    """补空格补到 n 格宽：一个汉字占两格。"""
    return text + " " * (n - sum(2 if ord(c) > 0x2e80 else 1 for c in text))

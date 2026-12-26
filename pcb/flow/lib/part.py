"""图纸上的一个符号：放在哪里、怎么转、每只引脚接哪个网络，位号和值写在哪里。

单位：1 格 = 2.54 mm，y 朝下。描述里写格，这里换成毫米。
"""
from __future__ import annotations

from . import symbols as sym
from .sexp import kid, kids

G = 2.54
GROUND = {"GND"}
Text = tuple  # (x, y, 往哪边写)；往哪边写是 "left"、"right" 或 "centre"


class Part:
    """多单元的器件（比如 FPGA，一个单元画一排引脚），每个单元是一个 Part，位号相同。"""

    def __init__(self, ref, lib_id, x, y, rot=0, mirror="", unit=1, value=None, fp=None,
                 nets=None, fields=None, dnp=False, ref_at=None, value_at=None, stub=None,
                 bom=True, show_value=True):
        """ref_at、value_at：位号和值自己指定位置，(dx, dy) 或 (dx, dy, 往哪边写)，单位格。
        stub：自动画的线头固定多长（格）；不给就按最长的网络名算。
        bom=False：不用买的东西，比如测试点、安装孔。"""
        lib = sym.describe(lib_id)
        self.ref, self.lib_id, self.unit = ref, lib_id, unit
        self.x, self.y, self.rot, self.mirror = x * G, y * G, rot, mirror
        self.value = lib["Value"] if value is None else value
        self.fp = lib["Footprint"] if fp is None else fp
        self.nets = {str(k): v for k, v in (nets or {}).items()}
        self.fields, self.dnp, self.stub = fields or {}, dnp, stub
        self.bom, self.show_value = bom, show_value
        self.own_place = {"Reference": ref_at, "Value": value_at}
        self.is_power = kid(sym.symbol(lib_id), "power") is not None        # 电源符号，不是真器件
        self.pins = {p.num: p for p in sym.pins(lib_id) if p.unit in (0, unit)}
        unknown = set(self.nets) - {p.num for p in sym.pins(lib_id)}
        if unknown:
            raise ValueError(f"{ref}（{lib_id}）没有这些引脚：{sorted(unknown)}")

    def at(self, num: str) -> tuple[float, float]:
        """引脚接线的那一端在图纸上的哪里。"""
        p = self.pins[str(num)]
        dx, dy = sym.place(p.x, p.y, self.rot, self.mirror)
        return self.x + dx, self.y + dy

    def out(self, num: str) -> tuple[int, int]:
        """从这只引脚往外接线，走哪个方向。"""
        return sym.outward(self.pins[str(num)], self.rot, self.mirror)

    def box(self) -> tuple[float, float, float, float]:
        """图形的外框，不算引脚。"""
        x0, y0, x1, y1 = sym.body(self.lib_id, self.unit)
        a = sym.place(x0, y0, self.rot, self.mirror)
        b = sym.place(x1, y1, self.rot, self.mirror)
        return (self.x + min(a[0], b[0]), self.y + min(a[1], b[1]),
                self.x + max(a[0], b[0]), self.y + max(a[1], b[1]))

    # ---- 位号和值写在哪里 --------------------------------------------------------------------
    def texts(self) -> dict[str, Text]:
        out = self._power_text() if self.is_power else self._usual_places()
        for name, own in self.own_place.items():
            if own is not None and not self.is_power:
                way = own[2] if len(own) > 2 else "right"
                out[name] = (self.x + own[0] * G, self.y + own[1] * G, way)
        return out

    def _power_text(self) -> dict[str, Text]:
        """电源符号只写名字，写在箭头前面：正电源朝上，地朝下；横着放的，写在左边或右边。"""
        dx, dy = 0, 1 if self.value in GROUND else -1
        for _ in range(self.rot // 90):                                     # 逆时针转 90 度
            dx, dy = dy, -dx
        if self.own_place["Value"]:
            spot = self.x, self.y + self.own_place["Value"][1] * G, "centre"
        elif dx:
            spot = self.x + 3.0 * dx, self.y, "right" if dx > 0 else "left"
        else:
            spot = self.x, self.y + (3.9 if dy > 0 else -3.8), "centre"
        return {"Reference": spot, "Value": spot}

    def _usual_places(self) -> dict[str, Text]:
        x0, y0, x1, y1 = self.box()
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        if len({(p.x, p.y) for p in self.pins.values()}) == 2:              # 两只脚的器件
            if len({round(self.at(n)[0], 2) for n in self.pins}) == 1:      # 竖着：写在右边
                return {"Reference": (x1 + 1.0, my - 1.1, "right"),
                        "Value": (x1 + 1.0, my + 1.1, "right")}
            return {"Reference": (mx, y0 - 1.3, "centre"), "Value": (mx, y1 + 1.4, "centre")}
        if self.rot or self.mirror:                                         # 转过的大器件：左上、左下
            return {"Reference": (x0, y0 - 1.3, "right"), "Value": (x0, y1 + 1.4, "right")}
        out = {}                                                            # 没转的：照库里画的位置
        for q in kids(sym.symbol(self.lib_id), "property"):
            if q[1] in ("Reference", "Value"):
                at, just = kid(q, "at"), kid(kid(q, "effects"), "justify", [])
                dx, dy = sym.place(float(at[1]), float(at[2]))
                way = "right" if "left" in just else "left" if "right" in just else "centre"
                out[q[1]] = (self.x + dx, self.y + dy, way)
        return out


def stored(rot: int, mirror: str, way: str) -> tuple[int, tuple]:
    """想让字横着、从锚点往 way 写，文件里该填什么角度、什么对齐方式。

    KiCad 按符号自己的方向记对齐方式，符号一转一翻，字的方向跟着变。
    这张表是把 12 种朝向各导出一次图量出来的，不是猜的。
    """
    angle = 90 if rot in (90, 270) else 0
    if way == "centre":
        return angle, ()
    rightward = {0: "left", 90: "right", 180: "right", 270: "left"}[rot]    # 往右写该填的
    other = {"left": "right", "right": "left"}
    if mirror == "y":
        rightward = other[rightward]
    return angle, (rightward if way == "right" else other[rightward],)

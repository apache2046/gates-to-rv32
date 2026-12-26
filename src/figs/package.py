"""“封装（上）”的手绘图。凡是说比例的，都按比例画。"""
import csv
import math
from pathlib import Path

from figlib import Fig
from reg import fig


def _pads() -> tuple[int, int]:
    """书里那颗芯片：焊盘的中心距和开口，µm。"""
    try:
        rows = list(csv.DictReader((Path(__file__).resolve().parents[2] / "asic/chip/pads.csv").open(encoding="utf-8")))
        west = [r for r in rows if r["side"] == "west"]
        return round(float(west[0]["y"]) - float(west[1]["y"])), round(float(west[0]["open"]))
    except (OSError, IndexError):
        return 122, 66


@fig("package_scale")
def scale():
    """1 像素 = 1 µm。"""
    f = Fig(860, 322)
    p, o = _pads()
    x0 = 68
    f.text(x0, 20, "电路板这一边：QFN 的两只脚", 14, "f-ink", anchor="start", weight=700)
    for k in range(2):
        f.raw(f'<rect x="{x0 + 500 * k}" y="38" width="225" height="74" rx="4" style="fill:var(--copper-bg);stroke:var(--copper-line);stroke-width:1.5"/>')
        f.text(x0 + 500 * k + 112, 75, "宽 225 µm", 13, "f-ink")
    f.wire((x0 + 112, 128), "h", x0 + 612, both=True, role="io", width=1.4)
    f.text(x0 + 362, 142, "间距 500 µm", 13, "f-ink", weight=650)
    y = 214
    f.text(x0, 184, "裸片这一边：四个焊盘", 14, "f-ink", anchor="start", weight=700)
    for k in range(4):
        f.raw(f'<rect x="{x0 + p * k}" y="{y}" width="{o}" height="{o}" rx="2" class="f-gold" stroke-width="1.3"/>')
    f.wire((x0 + o / 2, y + 80), "h", x0 + p + o / 2, both=True, role="io", width=1.4)
    f.text(x0 + (p + o) / 2, y + 95, f"间距 {p} µm", 13, "f-ink", weight=650)
    f.text(x0 + o / 2, y + 33, f"{o} µm", 12, "f-ink")
    f.raw(f'<circle cx="{x0 + 556}" cy="{y + 33}" r="37.5" class="f-seq" stroke-width="1.3"/>')
    f.text(x0 + 556, y + 33, "75", 13, "f-ink", mono=True)
    f.text(x0 + 556, y + 88, "一根头发丝", 13, "f-ink", weight=650)
    f.raw(f'<circle cx="{x0 + 684}" cy="{y + 33}" r="10.2" style="fill:var(--copper-line);stroke:var(--copper);stroke-width:1.3"/>')
    f.text(x0 + 684, y + 60, "20", 13, "f-ink", mono=True)
    f.text(x0 + 684, y + 88, "一根键合线", 13, "f-ink", weight=650)
    return f


@fig("package_flow")
def flow():
    f = Fig(860, 408)
    rows = [("整片晶圆", "seq", [("晶圆测试", "扎针，记下坏的"), ("磨薄", "750 → 250 µm"), ("切割", "刀每秒走 50 mm")]),
            ("一条引线框架", "comb", [("粘片", "120 °C，15 分钟"), ("打线", "每秒最多 17 根"), ("塑封", "175 °C，两三分钟"), ("后固化", "175 °C，4 – 8 小时"), ("打标记", "激光"), ("镀锡", "脚的底面"), ("切单", "锯开")]),
            ("一颗一颗", "mem", [("成品测试", "每小时最多 3 万颗"), ("编带", "一盘 2,500 颗"), ("烘干、封袋", "开袋以后计时")])]
    w, h, gap, n, y = 146, 62, 24, 0, 34
    where = {}
    for title, role, items in rows:
        f.text(12, y - 14, title, 13.5, f"t-{role}", anchor="start", weight=700)
        for k, (name, sub) in enumerate(items):
            col, line = k % 5, k // 5
            x, yy = 12 + col * (w + gap), y + line * (h + 20)
            n += 1
            f.rect(x, yy, w, h, f"f-{role}", 9, 'stroke-width="1.4"')
            f.text(x + 10, yy + 21, f"{n}  {name}", 14, "f-ink", anchor="start", weight=700)
            f.text(x + 10, yy + 43, sub, 12, "f-ink2", anchor="start")
            where[n] = (x, yy)
        y += (1 + (len(items) - 1) // 5) * (h + 20) + 28
    for a in range(1, n):
        (x1, y1), (x2, y2) = where[a], where[a + 1]
        if y1 == y2:
            f.wire((x1 + w + 2, y1 + h / 2), "h", x2 - 2, width=1.8)
        else:
            my = (y1 + h + y2) / 2 if y2 - y1 < h + 24 else y1 + h + 10
            f.wire((x1 + w / 2, y1 + h + 1), "v", my, "h", x2 + w * .72, "v", y2 - 2, width=1.8)
    f.note(690, 65, "裸片只在这三步是\n连成一片的", "io", 12)
    f.note(724, 347, "打线最慢：一台粘片机\n要十几台打线机来配", "gold", 12)
    return f


def coil(f, x, y, n=4, r=7.5, role="hot"):
    """一个竖着的电感，返回下端的 y。"""
    d = f"M{x},{y}" + "".join(f" a{r},{r} 0 0 1 0,{2 * r}" for _ in range(n))
    f.raw(f'<path d="{d}" class="b-none s-{role}" stroke-width="2.2" stroke-linecap="round"/>')
    return y + 2 * r * n


def ground(f, x, y):
    for k, w in enumerate((14, 9, 4)):
        f.line(x - w, y + 5 * k, x + w, y + 5 * k, width=2)


@fig("package_circuit")
def circuit():
    f = Fig(860, 392)
    f.group(250, 92, 352, 176, "芯片里面", role="comb", size=13)
    x = 330
    f.text(x, 14, "板上的 3.3 V", 13, "f-ink", weight=650)
    f.line(x - 40, 28, x + 40, 28, width=2.4)
    f.wire((x, 28), "v", 34, arrow=False)
    e = coil(f, x, 34)
    f.wire((x, e), "v", 124, arrow=False)
    f.text(x - 16, 62, "三根长线", 12.5, "t-hot", anchor="end", weight=650)
    p = f.fet("p", x, 150, on=False)
    m = f.fet("n", x, 214, on=True)
    f.wire(p["b"], "v", 188, arrow=False)
    f.dot(x, 182)
    f.wire(m["b"], "v", 282, arrow=False)
    e = coil(f, x, 282)
    f.wire((x, e), "v", 356, arrow=False)
    ground(f, x, 356)
    f.text(x + 24, 362, "板上的地：永远是 0 V", 13, "f-ink", anchor="start", weight=650)
    f.text(x - 16, 312, "打到底部焊盘的线", 12.5, "t-hot", anchor="end", weight=650)
    f.text(p["g"][0] - 8, 150, "", 12)
    f.wire((x, 182), "h", 640, arrow=False, width=2)
    f.text(480, 168, "输出", 13, "f-ink", weight=650)
    f.line(628, 210, 652, 210, width=2.6)
    f.line(628, 218, 652, 218, width=2.6)
    f.wire((640, 182), "v", 210, arrow=False)
    f.wire((640, 218), "v", 338, arrow=False)
    ground(f, 640, 338)
    f.text(662, 214, "负载 15 pF", 13, "f-ink", anchor="start")
    # 电流：从电容出来，经过输出、N 管、地线，回到板上的地
    f.wire((620, 196), "h", x + 18, "v", 272, role="hot", dash=True, width=2.2)
    f.text(480, 212, "放电的电流", 12.5, "t-hot", weight=650)
    f.dot(x, 254, "hot", 4.5)
    f.note(474, 243, "芯片的地 = L × 电流变化的快慢", "hot", 12.5)
    f.text(20, 176, "输出从 1 变 0：", 13.5, "f-ink", anchor="start", weight=700)
    f.text(20, 200, "N 管打开，电容里的电", 13, "f-ink2", anchor="start")
    f.text(20, 220, "经过地线回到板上。", 13, "f-ink2", anchor="start")
    f.text(690, 268, "十几个输出一起放电，", 13, "f-ink2", anchor="start")
    f.text(690, 288, "都挤过同一组地线", 13, "f-ink2", anchor="start")
    return f


@fig("package_escape")
def escape():
    """BGA 的左上角四分之一，按比例：1 mm = 118 像素。"""
    f = Fig(860, 338)
    s, pitch, land = 118, 0.5, 0.28
    for k, (x0, line, title, sub) in enumerate(((26, 0.10, "线宽、间距各 0.10 mm", "中间塞不下一根线：只有外圈出得来"), (466, 0.07, "线宽、间距各 0.07 mm", "塞得下一根：第二圈也出得来"))):
        f.text(x0 + 184, 18, title, 14, "f-ink", weight=700)
        f.text(x0 + 184, 38, sub, 12.5, "f-ink2")
        y0 = 92
        fits = pitch - land >= 3 * line - 1e-9
        for j in range(4):
            for i in range(6):
                x, y = x0 + 34 + i * pitch * s, y0 + 12 + j * pitch * s
                role = "mem" if j == 0 else "data" if j == 1 and fits else "io"
                f.raw(f'<circle cx="{x:g}" cy="{y:g}" r="{land / 2 * s:g}" class="f-{role}" stroke-width="1.4"/>')
                if role != "io":
                    if j == 0:
                        f.raw(f'<path d="M{x:g},{y - land / 2 * s:g} V58" class="b-none s-mem" stroke-width="{line * s:g}" stroke-linecap="round"/>')
                    else:
                        f.raw(f'<path d="M{x + 8:g},{y - 13:g} L{x + pitch * s / 2:g},{y - 13 - pitch * s / 2 + 8:g} V58" class="b-none s-data" stroke-width="{line * s:g}" stroke-linecap="round" stroke-linejoin="round"/>')
                else:
                    f.text(x, y, "?", 14, "f-dim", weight=700)
    f.text(430, 322, "球的间距 0.5 mm，焊盘 0.28 mm，中间只剩 0.22 mm。一根线两边还要各留一份间距，一共要三份", 12.5, "f-ink2")
    return f

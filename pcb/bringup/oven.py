"""一块板进炉子：板上每一处现在几度。板子切成 5 mm 的方格，零件是坐在格子上的一块块热容。

    python3 oven.py                          回流焊炉，推荐的曲线；几个地方各到几度，合不合格
    python3 oven.py --peak 235 --soak 0      换一条曲线：峰值、恒温多少秒（选项名见 RECIPE）
    python3 oven.py --way toaster            小烤箱：没有热风，靠发热管照；亮的金属壳把热反射掉
    python3 oven.py --way plate --peak 260   放在加热台上，台面 260 °C，只有底下热
    python3 oven.py --lead 1                 有铅的锡膏
    python3 oven.py --copper 0               板里没有铜平面：热不会往旁边走，各处差得远
热怎么走：空气从表面进（h × 面积 × 温差），再加辐射；板里顺着两层铜平面往旁边走；零件从自己的表面吸热，再从脚传给板子。
材料的数见 data/SOURCE.txt；零件的热容是照外形估的，差两三成很正常。
"""
import math
import sys

import board
from show import answer, given, option, table

CELL = 5.0                                        # 格子边长，mm
STEP = 0.25                                       # 每步 0.25 s
ROOM = 25.0
# 三种加热的办法：（上面的换热系数，下面的，上面的空气跟不跟着炉子热）。W/m²K：回流焊炉 40 – 80，取 50；没有风的 10
WAYS = {"oven": (50.0, 50.0, True), "toaster": (10.0, 10.0, True), "plate": (10.0, 0.0, False)}
GAP = 0.030 / 0.15e-3                             # 板子和加热台之间总有一层空气，当它 0.15 mm 厚：200 W/m²K
# 锡膏：（熔点，液相以上最少、最多几秒，峰值最低、最高几度，名字）。无铅的照 Indium10.8HF 第 2 页“Acceptable”一栏
PASTE = {0: (217.0, 30, 120, 228.0, 262.0, "无铅 SAC305"), 1: (183.0, 30, 120, 205.0, 235.0, "有铅 Sn63Pb37")}
# 炉子的曲线：每秒升几度；恒温从几度到几度，多少秒；峰值几度，停多少秒；每秒降几度
RECIPES = {("oven", 0): {"up": 1.6, "from": 160.0, "to": 190.0, "soak": 80.0, "peak": 246.0, "hold": 30.0, "down": 3.0},
           ("oven", 1): {"up": 1.6, "from": 120.0, "to": 150.0, "soak": 80.0, "peak": 222.0, "hold": 40.0, "down": 3.0},
           ("toaster", 0): {"up": 1.0, "from": 160.0, "to": 190.0, "soak": 80.0, "peak": 260.0, "hold": 60.0, "down": 1.0},
           ("toaster", 1): {"up": 1.0, "from": 120.0, "to": 150.0, "soak": 80.0, "peak": 230.0, "hold": 60.0, "down": 1.0},
           ("plate", 0): {"up": 1.5, "from": 160.0, "to": 190.0, "soak": 60.0, "peak": 260.0, "hold": 60.0, "down": 1.5},
           ("plate", 1): {"up": 1.5, "from": 120.0, "to": 150.0, "soak": 60.0, "peak": 230.0, "hold": 60.0, "down": 1.5}}

# 零件：封装名的开头 -> (长, 宽, 高 mm, 每立方毫米每度几毫焦, 脚一共传多少 W/K, 黑度)。钢壳里大半是空的，塑封约 1.8，陶瓷约 3.2；
# 黑度：塑料、陶瓷、阻焊 0.9，亮的金属壳 0.15
BODY = {"USB_C": (8.9, 7.3, 3.2, 1.5, 0.10, 0.15), "QFN-48": (7.0, 7.0, 0.9, 1.8, 0.30, 0.9), "LQFP-64": (10.0, 10.0, 1.4, 1.8, 0.08, 0.9),
        "LED_RGB": (5.0, 5.0, 1.6, 1.8, 0.03, 0.9), "SOIC-8_5.3": (5.3, 5.3, 1.9, 1.8, 0.02, 0.9), "SOIC-8_3.9": (4.9, 3.9, 1.5, 1.8, 0.02, 0.9),
        "TSSOP-14": (5.0, 4.4, 1.0, 1.8, 0.02, 0.9), "microSD": (14.0, 15.0, 1.3, 1.6, 0.06, 0.15), "Jack": (12.0, 6.0, 5.0, 1.2, 0.04, 0.9),
        "SW_Push": (5.1, 5.1, 1.5, 1.6, 0.02, 0.9), "Oscillator": (3.2, 2.5, 1.2, 2.5, 0.02, 0.15), "Crystal": (3.2, 2.5, 0.8, 2.5, 0.02, 0.15),
        "C_0603": (1.6, 0.8, 0.8, 3.2, 0.02, 0.9), "C_0805": (2.0, 1.25, 1.25, 3.2, 0.03, 0.9), "R_0603": (1.6, 0.8, 0.45, 3.0, 0.02, 0.9)}
# 看哪几个地方：（位号，看脚还是看身子，最高许几度，叫什么）。灯：它自己的手册第 12 页建议最高 240 ± 5 °C
WATCH = [("C41", "pad", 260.0, "一只 0603 电容"), ("U1", "pad", 260.0, "FPGA 底下的大焊盘"), ("J1", "pad", 260.0, "USB 插座的脚"),
         ("U4", "pad", 260.0, "USB 桥的脚"), ("D1", "body", 245.0, "三色灯的身子")]
# 同一页还画了两条曲线。最烫的那一段，无铅的：220 °C 以上不超过 50 秒；有铅的：183 °C 以上不超过 90 秒
LAMP = {0: (220.0, 50), 1: (183.0, 90)}

# 板子：FR-4 每立方毫米每度 2.0 毫焦，1.6 mm 厚；两层完整的铜平面 15.2 µm，外面两层 35 µm，算一半有铜
COPPER = (2 * 0.0152 + 2 * 0.035 * 0.5) * (option("copper", 1) if given("copper") != "0" else 0.0)              # 一共多厚的铜，mm
SHEET = 1.6 * 2.0 + COPPER * 3.45                                            # 每平方毫米每度几毫焦
ACROSS = COPPER * 1e-3 * 390 + 1.6e-3 * 0.8                                  # 一格传给旁边一格，W/K（和格子大小无关）


def curve(r):
    """炉子（或者台面）的温度曲线：[(秒, 度)]，中间连直线。"""
    out, t, now = [(0.0, ROOM)], 0.0, ROOM
    for to, rate, seconds in ((r["from"], r["up"], 0), (r["to"], 0, r["soak"]), (r["peak"], r["up"], 0), (r["peak"], 0, r["hold"]), (50.0, r["down"], 0)):
        t, now = t + (seconds if not rate else abs(to - now) / rate), to
        out.append((t, to))
    return out


def on(points, t):
    for (t0, a), (t1, b) in zip(points, points[1:]):
        if t <= t1:
            return a + (b - a) * (t - t0) / (t1 - t0) if t1 > t0 else b
    return points[-1][1]


def shine(black, a, b):
    """一个面和四周之间，每平方米每度辐射多少瓦。black 是黑度，a、b 是两边的温度。"""
    x, y = a + 273.15, b + 273.15
    return black * 5.67e-8 * (x * x + y * y) * (x + y)


def grid(b):
    """板子的格子，和坐在上面的零件：[(位号, 热容 J/K, 露出来的面积 m², 传给板子 W/K, 黑度, [(压着哪一格, 占几成)])]。"""
    nx, ny = round(b.size[0] / CELL), round(b.size[1] / CELL)
    parts, shade = [], [0.0] * (nx * ny)
    for p in b.data["parts"]:
        shape = b.parts[p["ref"]].shape
        size = next((v for k, v in BODY.items() if shape.startswith(k)), None)
        if size is None or p["side"] != "F":
            continue                                                         # 插件（VGA、键盘、排针）最后用手焊，不进炉子
        (w, d, h, heat, legs, black), (x, y) = size, p["at"]
        if p["rot"] % 180:
            w, d = d, w
        under = {}
        for k in range(nx * ny):
            i, j = k % nx * CELL, k // nx * CELL
            a = max(min(x + w / 2, i + CELL) - max(x - w / 2, i), 0) * max(min(y + d / 2, j + CELL) - max(y - d / 2, j), 0)
            if a:
                shade[k] += a / CELL ** 2
                under[k] = a
        cells = [(k, a / sum(under.values())) for k, a in under.items()]
        parts.append((p["ref"], w * d * h * heat * 1e-3, (w * d + 2 * (w + d) * h) * 1e-6, legs, black, cells))
    return nx, ny, parts, [min(s, 1.0) for s in shade]


def bake(b, points, way="oven"):
    """返回 [(秒, 炉子几度, [WATCH 里每个地方几度])]，每秒一行。"""
    nx, ny, parts, shade = grid(b)
    high, low, follow = WAYS[way]
    area, cap = (CELL * 1e-3) ** 2, SHEET * CELL ** 2 * 1e-3
    T, P = [ROOM] * (nx * ny), [ROOM] * len(parts)
    seat = {p[0]: k for k, p in enumerate(parts)}
    out = []
    for n in range(int(points[-1][0] / STEP) + 1):
        a = on(points, n * STEP)
        up = a if follow else ROOM                                           # 加热台：上面是屋子里的空气
        if n * STEP % 1 == 0:
            out.append((n * STEP, a, [P[seat[r]] if what == "body" else sum(T[k] * w for k, w in parts[seat[r]][5]) for r, what, *_ in WATCH]))
        flow = [0.0] * (nx * ny)
        for k, x in enumerate(T):
            for near in ((k + 1,) if k % nx + 1 < nx else ()) + ((k + nx,) if k + nx < nx * ny else ()):                # 旁边的格子
                q = ACROSS * (T[near] - x)
                flow[k] += q
                flow[near] -= q
            flow[k] += area * ((high + shine(0.9, up, x)) * (up - x) * (1 - shade[k])
                               + ((low if follow else GAP) + shine(0.9, a, x)) * (a - x))
        new = []
        for (_, heat, skin, legs, black, cells), x in zip(parts, P):         # 零件：表面吸热，从脚传给板子
            g = skin * (high + shine(black, up, x))
            goal = (g * up + legs * sum(w * T[k] for k, w in cells)) / (g + legs)                   # 等得够久，它会到几度
            far = STEP * (g + legs) / heat                                   # 小零件不到一秒就跟上了，照指数算才不会冲过头
            mean = goal + (x - goal) * (1 - math.exp(-far)) / far
            for k, w in cells:
                flow[k] -= legs * w * (T[k] - mean)
            new.append(goal + (x - goal) * math.exp(-far))
        P, T = new, [x + STEP / cap * f for x, f in zip(T, flow)]
    return out


def judge(rows, paste):
    """每个地方：最高几度，液相以上几秒，每秒最多升几度、降几度，和锡膏、零件的限度比。"""
    melt, least, most, low, high, _ = paste
    out = []
    for n, (_, what, limit, name) in enumerate(WATCH):
        x = [r[2][n] for r in rows]
        top, above = max(x), sum(1 for v in x if v > melt)
        steps = [(b - a) / 10 for a, b in zip(x, x[10:])]
        rise, fall, bad = max(steps), -min(steps), []
        if what == "pad":
            bad += ["没有熔"] if top < melt else ["不够热"] if top < low else ["锡膏过热"] if top > high else []
            bad += [f"液态只有 {above} 秒"] if melt < top and above < least else [f"液态 {above} 秒，太久"] if above > most else []
        bad += [f"超过它的 {limit:.0f} °C"] if top > limit else []
        bad += ["升得太快"] if rise > 3.0 else []
        bad += ["降得太快"] if fall > 6.0 else []
        out.append((name, top, above, rise, fall, "，".join(bad)))
    return out


def lamp(rows, lead=0):
    """三色灯在它自己那条线以上待了几秒（D1 是 WATCH 里的最后一个）。"""
    return sum(1 for r in rows if r[2][-1] > LAMP[lead][0])


def main():
    b, lead, way = board.load("g1"), int(option("lead", 0)), given("way", "oven")
    r = {k: option(k, v) for k, v in RECIPES[way, lead].items()}
    rows = bake(b, curve(r), way)
    got = judge(rows, PASTE[lead])
    tops, late = [g[1] for g in got], max(a - min(x) for t, a, x in rows if t < curve(r)[1][0])
    if answer({"rows": [[t, a, x] for t, a, x in rows[::2]], "names": [w[3] for w in WATCH], "judge": got, "melt": PASTE[lead][0],
               "spread": max(tops) - min(tops), "late": late, "recipe": r, "lamp": lamp(rows, lead)}):
        return
    what = {"oven": "热风", "toaster": "烤箱里", "plate": "台面"}[way]
    print(f"  {PASTE[lead][5]}，{PASTE[lead][0]:.0f} °C 以上是液体。{what}：每秒升 {r['up']:g} °C，"
          f"{r['from']:.0f} – {r['to']:.0f} °C 走 {r['soak']:.0f} 秒，最高 {r['peak']:.0f} °C 停 {r['hold']:.0f} 秒")
    table(("哪里", "最高 °C", "液态几秒", "每秒升", "每秒降", ""),
          [(n, f"{x:.0f}", s, f"{u:.1f}", f"{d:.1f}", bad or "合格") for n, x, s, u, d, bad in got], left=(0, 5))
    print(f"  最热和最凉的差 {max(tops) - min(tops):.0f} °C；第一段升温的时候，板子落后 {late:.0f} °C")
    print(f"  三色灯在 {LAMP[lead][0]:.0f} °C 以上 {lamp(rows, lead)} 秒，它的手册画的是不超过 {LAMP[lead][1]} 秒")
    sys.exit(1 if any(g[5] for g in got) else 0)


if __name__ == "__main__":
    main()

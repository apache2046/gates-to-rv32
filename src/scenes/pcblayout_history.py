"""四层板 core 谈判的账本：哪里被抢过，那里就高起来。数据是 pcb/layout/history.py 重新布一遍 core 时拍下来的，存在 pcb/layout/data/history.json。
一个柱子 1 mm 见方，高度是这一平方毫米里记的账加起来（一个格点被抢过一轮加 0.5，正反两面都算），10 画成 1 mm 高。颜色是哪一段时间加上去的。底下的线是最后布好的样子。"""
# data: src/scenes/_layout.py
# data: pcb/layout/data/history.json
# data: pcb/flow/out/core/board.json
# data: pcb/flow/out/core/routes.json
import json

import _layout as L
from kit import Scene

b = L.Board("core")
shots = json.loads((L.ROOT / "pcb/layout/data/history.json").read_text(encoding="utf-8"))["shots"]
KEEP = [q for q in shots if q["round"] in (1, 6, 25)] + [shots[-1]]
UP = 0.1
TINTS = ["#f4cf4e", "#f0953c", "#dd5440", "#8d2f7c"]
s = Scene(azim=-30, elev=33, size=(1500, 1120), margin=0.05)
W, H = b.w, b.h
with s.group("board", "电路板"):
    s.box("fr4", (0, 0, -1.6), (W, H, 0), bevel=0.4, tint="#e9e3cd")
with s.group("lines", "最后布好的线"):
    L.ribbons(s, "white", b.tracks("B"), 0.03, fat=1.1, tint="#9db7ea")
    L.ribbons(s, "white", b.tracks("F"), 0.05, fat=1.1, tint="#dfae92")
    L.plates(s, "white", b.pads("F"), 0.07, tint="#dcc9a2")

old: dict = {}
top_at = max(KEEP[-1]["cells"], key=lambda c: c[2])
seen = [("第一轮：谁都走最近的路", "撞在一起的地方，每个格点记半分"), ("第 {} 轮", "矮的山头不再长：那里的线已经让开了"),
        ("第 {} 轮", "还在长的全在芯片四周，别处都谈妥了"), ("第 {} 轮：谈拢了", "最后二十九轮只剩两根线，抢的全是芯片下沿这一小块")]
for q, tint, (title, note) in zip(KEEP, TINTS, seen):
    s.step(title.format(q["round"]), note)
    grow = []
    for y, x, v in q["cells"]:
        was = old.get((y, x), 0.0)
        if v > was:
            yb = H - 1 - y
            grow.append((x + 0.06, yb + 0.06, was * UP, x + 0.94, yb + 0.94, v * UP))
            old[y, x] = v
    with s.group(f"r{q['round']}", f"到第 {q['round']} 轮为止加上去的"):
        s.boxes("white", grow, bevel=0, tint=tint)
    print("HISTORY", q["round"], len(grow), "columns grew, highest", max(old.values()))
k = len(KEEP)
x, y, v = top_at[1] + 0.5, H - 0.5 - top_at[0], top_at[2]
s.label("抢得最凶的一平方毫米", (x, y, v * UP), side="L", sub="芯片的下沿", steps=(k, k))
first = max(KEEP[0]["cells"], key=lambda c: c[2])
s.label("一开始最挤的地方", (first[1] + 0.5, H - 0.5 - first[0], first[2] * UP), side="L", steps=(1, 1))
j = [p for p in b.b["pads"] if p["ref"] == "J2"]
jx, jy = b.up((max(p["at"][0] for p in j), min(p["at"][1] for p in j)))
s.label("插座 J2", (jx, jy, 0.1), side="R", sub="离芯片远，没有人抢", steps=(1, k))
s.done()

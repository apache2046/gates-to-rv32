"""三维图上页面：Blender 渲染好的图 + 网页画的文字和引线，外加能转动的模型。

书稿里写     @scene mosfet w=560 :: 图注            w：画的东西有多宽（像素），文字放在它两边；不写就尽量大
图、文字的位置、模型都由 tools/blend/render.py 事先做好，放在 src/scenes/out/；这里不需要 Blender。
"""
from __future__ import annotations

import hashlib
import json
import shutil
from html import escape
from pathlib import Path

from figlib import Fig, tw

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "src/scenes/out"
BIG, SMALL = 13.5, 11.5


def load(name: str) -> dict | None:
    p = OUT / f"{name}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def publish(name: str, info: dict) -> None:
    """把图和模型放到 book/img/3d/；内容没变就不动。"""
    dst = ROOT / "book/img/3d"
    dst.mkdir(parents=True, exist_ok=True)
    for f in [*info["files"], *([f"{name}.m3d.js"] if info.get("model") else [])]:
        a, b = OUT / f, dst / f
        if not b.exists() or a.read_bytes() != b.read_bytes():
            shutil.copyfile(a, b)


def _side(q: dict) -> str:
    first = q.get("pn", {}).get(str(q["steps"][0]), q["p"])      # 凑近看的步骤里，同一处文字在画面上另有位置（pn）
    return q["side"] or ("L" if first[0] < 0.5 else "R")


def _near(info: dict, k: int) -> bool:
    return bool(info["steps"]) and "near" in info["steps"][k - 1]


def _shown(q: dict, info: dict, k: int):
    """第 k 步里这处文字（尺寸线）的位置；这一步没有它就是 None。"""
    if not q["steps"][0] <= k <= q["steps"][1]:
        return None
    return q.get("pn", {}).get(str(k)) if _near(info, k) else q["p"]


def _tall(q: dict) -> float:
    return 34 if q["sub"] else 21


def _width(q: dict) -> float:
    return max(tw(q["t"], BIG) * 1.04, tw(q["sub"], SMALL))


def _spread(items: list[tuple[float, float]], lo: float, hi: float) -> list[float]:
    """一列文字：每条想待在自己的高度，太挤就互相推开，总体尽量不动。items 按高度排好，每个是（想要的位置，占多高）。"""
    ys: list[float] = []
    for want, h in items:
        ys.append(max(want, (ys[-1] + (items[len(ys) - 1][1] + h) / 2) if ys else lo + h / 2))
    if ys and ys[-1] > hi - items[-1][1] / 2:
        ys[-1] = hi - items[-1][1] / 2
        for i in range(len(ys) - 2, -1, -1):
            ys[i] = min(ys[i], ys[i + 1] - (items[i][1] + items[i + 1][1]) / 2)
    return ys


def geometry(info: dict, w: float | None, W: float = 860, maxh: float = 560) -> dict:
    """所有步骤共用一个版面：两边各留多宽写字，图放在哪里。按东西本身的外框来排（w 也是指它有多宽），四周那圈淡淡的影子可以伸到文字下面去。"""
    u0, v0, u1, v1 = info.get("obj", [0, 0, 1, 1])
    cols = {s: [q for q in info["labels"] if _side(q) == s] for s in "LRTB"}
    wl, wr = (max((_width(q) for q in cols[s]), default=-26) + 26 for s in "LR")
    pl = pr = pt = pb = 0.0
    for _ in range(4):                                 # 尺寸线会伸到东西外面：给它们留出位置，图因此小一点，再算一遍
        iw = min(W - wl - wr - pl - pr, w or 1e9) / (u1 - u0)
        ih = iw * info["h"] / info["w"]
        if ih * (v1 - v0) > maxh:
            iw, ih = iw * maxh / (ih * (v1 - v0)), maxh / (v1 - v0)
        box = (u0 * iw, v0 * ih, u1 * iw, v1 * ih)      # 东西在图里的外框
        xs, ys = [box[0], box[2]], [box[1], box[3]]
        for q in info["dims"]:
            if not any(q["steps"][0] <= k <= q["steps"][1] and not _near(info, k) for k in range(1, max(1, len(info["steps"])) + 1)):
                continue                               # 只在凑近看的步骤里出现，画在图里面，不另占地方
            (ax, ay), (bx, by), m = _dim(q, iw, ih)
            xs += [ax - 5, ax + 5, bx - 5, bx + 5, (ax + bx) / 2 - m, (ax + bx) / 2 + m]
            ys += [ay - 5, ay + 5, by - 5, by + 5, (ay + by) / 2 - 10, (ay + by) / 2 + 10]
        pl, pr, pt, pb = box[0] - min(xs), max(xs) - box[2], box[1] - min(ys), max(ys) - box[3]
    ow, oh = box[2] - box[0], box[3] - box[1]
    wl, wr = wl + pl, wr + pr
    top, bot = (max((_tall(q) for q in cols[s]), default=-14) + 14 + p for s, p in (("T", pt), ("B", pb)))
    top, bot = max(top, 4), max(bot, 0.62 * (ih - box[3]))      # 影子多半落在下面，留出一段
    # 文字比图还高的一列：版面跟着长高
    need = max(sum(_tall(q) for q in cols[s] if _shown(q, info, k)) for s in "LR" for k in range(1, max(1, len(info["steps"])) + 1)) + 4
    H = max(oh + top + bot, need)
    x, y = (W - wl - ow - wr) / 2 + wl, top + max(0, (H - top - bot - oh) / 2)
    return {"W": W, "H": H, "x": x - box[0], "y": y - box[1], "w": iw, "h": ih, "l": x - pl, "r": x + ow + pr, "t": y - pt, "b": y + oh + pb}


def _dim(q: dict, iw: float, ih: float, ends=None) -> tuple:
    """一条尺寸线在图里的两个端点（挪开 off 以后），和文字有多宽的一半。"""
    (ax, ay), (bx, by) = ((p[0] * iw, p[1] * ih) for p in (ends or (q["p"], q["q"])))
    ln = max(1.0, ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5)
    nx, ny = -(by - ay) / ln * q["off"], (bx - ax) / ln * q["off"]
    return (ax + nx, ay + ny), (bx + nx, by + ny), tw(q["t"], 12) / 2 + 4


def overlay(info: dict, g: dict, k: int, href: str) -> Fig:
    f = Fig(g["W"], g["H"])
    near = _near(info, k)
    box = " ".join(f"{v:g}" for v in info.get("obj", [0, 0, 1, 1]))      # 东西在图里的外框：检查页面时量它，不量四周的影子

    def at(p):
        return g["x"] + p[0] * g["w"], g["y"] + p[1] * g["h"]

    def frame(a, b, r):
        return f'x="{a[0]:.1f}" y="{a[1]:.1f}" width="{b[0] - a[0]:.1f}" height="{b[1] - a[1]:.1f}" rx="{r}"'
    clip = ""
    if near:                                           # 凑近看的一步：图铺满东西的外框，圆角，外面一道细线
        o = info.get("obj", [0, 0, 1, 1])
        pane, cid = frame(at(o[:2]), at(o[2:]), 14), "s3n" + hashlib.md5(href.encode()).hexdigest()[:8]
        f.raw(f'<clipPath id="{cid}"><rect {pane}/></clipPath>')
        clip = f' clip-path="url(#{cid})"'
    f.raw(f'<image data-obj="{box}"{clip} href="{escape(href)}" x="{g["x"]:.1f}" y="{g["y"]:.1f}" width="{g["w"]:.1f}" height="{g["h"]:.1f}"/>')
    if near:
        f.raw(f'<rect {pane} class="s3-near"/>')
    elif k < len(info["steps"]) and "frame" in info["steps"][k]:      # 下一步要凑近看哪里
        u0, v0, u1, v1 = info["steps"][k]["frame"]
        a, b = at((u0, v0)), at((u1, v1))
        gx, gy = max(0, 16 - (b[0] - a[0])) / 2, max(0, 16 - (b[1] - a[1])) / 2
        pane = frame((a[0] - gx, a[1] - gy), (b[0] + gx, b[1] + gy), 5)
        f.raw(f'<rect {pane} class="s3-halo"/><rect {pane} class="s3-next"/>')

    def leader(pts, end):
        d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        f.raw(f'<path d="{d}" class="s3-halo"/><path d="{d}" class="s3-lead"/><circle cx="{end[0]:.1f}" cy="{end[1]:.1f}" r="3.4" class="s3-dot"/>')
    labs = [(q, p) for q, p in ((q, _shown(q, info, k)) for q in info["labels"]) if p]
    for s in "LR":
        qs = sorted((x for x in labs if _side(x[0]) == s), key=lambda x: x[1][1])
        ys = _spread([(at(p)[1], _tall(q)) for q, p in qs], 2, g["H"] - 2)
        for (q, p), y in zip(qs, ys):
            a = at(p)
            edge = g["l"] if s == "L" else g["r"]
            d = -1 if s == "L" else 1
            leader([(edge + d * 16, y), (edge + d * 4, y), a], a)
            tx, anchor = edge + d * 21, "end" if s == "L" else "start"
            f.text(tx, y - (7.5 if q["sub"] else 0), q["t"], BIG, "f-ink", anchor=anchor, weight=650)
            if q["sub"]:
                f.text(tx, y + 9.5, q["sub"], SMALL, "f-ink2", anchor=anchor)
    for s in "TB":
        for q, p in (x for x in labs if _side(x[0]) == s):
            a = at(p)
            y = g["t"] - 14 - _tall(q) / 2 if s == "T" else g["b"] + 14 + _tall(q) / 2
            leader([(a[0], y + (_tall(q) / 2 if s == "T" else -_tall(q) / 2)), a], a)
            f.text(a[0], y - (7.5 if q["sub"] else 0), q["t"], BIG, "f-ink", weight=650)
            if q["sub"]:
                f.text(a[0], y + 9.5, q["sub"], SMALL, "f-ink2")
    for q in info["dims"]:
        p = _shown(q, info, k)
        if not p:
            continue
        (ax, ay), (bx, by), m = _dim(q, g["w"], g["h"], p if near else None)
        ax, ay, bx, by = ax + g["x"], ay + g["y"], bx + g["x"], by + g["y"]
        d = f"M{ax:.1f},{ay:.1f} L{bx:.1f},{by:.1f}"
        f.raw(f'<path d="{d}" class="s3-halo"/><path d="{d}" class="s3-lead" marker-start="url(#ah-ink)" marker-end="url(#ah-ink)"/>')
        cx, cy = (ax + bx) / 2, (ay + by) / 2
        f.raw(f'<rect x="{cx - m:.1f}" y="{cy - 9:.1f}" width="{2 * m:.1f}" height="18" rx="5" class="s3-plate"/>')
        f.text(cx, cy, q["t"], 12, "f-ink", weight=600)
    return f


def art(name: str, info: dict, w: float | None, base: str) -> tuple[str, list[str]]:
    """返回放进图框里的 HTML 和检查出来的问题。"""
    publish(name, info)
    g = geometry(info, w)
    many = len(info["steps"]) > 1
    msgs, svgs = [], []
    for k, fn in enumerate(info["files"], 1):
        f = overlay(info, g, k, f"{base}3d/{fn}")
        msgs += [f"第 {k} 步：{m}" if many else m for m in f.lint()]
        svgs.append(f'<div class="s3-pic"{" hidden" if k > 1 else ""}>{f.svg()}</div>')
    data = {"name": name, "base": base, "h": round(g["H"]), "model": bool(info.get("model")), "steps": [[s["title"], s["note"]] for s in info["steps"]] if many else []}
    return f'<div class="s3" data-w="scene3d" data-args="{escape(json.dumps(data, ensure_ascii=False))}"><div class="s3-still">{"".join(svgs)}</div></div>', msgs

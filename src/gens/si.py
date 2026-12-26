"""si 一章的数据图。画图的代码就是 pcb/si/si_plots.py（读者用 make plot-… 画的是同一份），这里只负责运行、取数据、套上图注。
SCK 的那两棵树也在这里画：长度从布好的板子上读，板子重新布过，图就跟着变。"""
from __future__ import annotations

import itertools
import json
from pathlib import Path

import markup
import runner
from figlib import Fig
from genlib import chart_figure, data_block, gen, lab_module

HERE = Path(__file__).resolve().parents[2] / "pcb" / "si"
si_plots = lab_module("pcb/si/si_plots.py")
CAPS, PINS = ([t.split(",") for t in (HERE / "data" / f).read_text(encoding="utf-8").splitlines() if not t.startswith("#")] for f in ("caps.csv", "pins.csv"))

# 每个实验除了自己和 show.py，还用到哪些文件；BOARD 是读板子要用的
BOARD = [f"pcb/{f}" for f in ("si/net.py", "si/data/pins.csv", "si/data/first.csv", "flow/lib/paths.py", "flow/lib/walls.py",
                              "g1/out/board.json", "g1/out/routes.json", "g1/out/stats.json", "g1/out/g1.net")]
USES = {"edge": ["line.py"], "bounce": ["line.py", "ng.py"], "term": ["line.py"], "sck": ["line.py", "data/drivers.csv"],
        "z0": ["field.py"], "cut": ["plane.py"], "xtalk": ["line.py", "field.py"], "decap": ["ng.py", "data/caps.csv"], "eye": ["field.py"],
        "emit": ["line.py", "sck.py", "slot.py", "plane.py", "data/drivers.csv"]}


def ask(command: str, uses: list[str], board: bool) -> dict:
    """运行一个实验，取回 --json 打印的数据。"""
    file = command.split()[0]
    r = runner.run(f"python3 -B {command} --json", "pcb/si", scope=[f"pcb/si/{f}" for f in ["show.py", file, *uses]] + (BOARD if board else []))
    if r.rc:
        raise RuntimeError(f"{command} 返回 {r.rc}\n{r.out[-1500:]}")
    return json.loads(r.out.strip().splitlines()[-1])


@gen("si_plot")
def si_plot(pg, pos, kw, cap):
    """@gen si_plot 名字 :: 图注　　名字见 si_plots.PLOTS"""
    command, draw = si_plots.PLOTS[pos[0]]
    svgs, head, rows = draw(ask(command, USES[pos[0]], pos[0] in ("sck", "emit")))
    return chart_figure(pg, svgs, cap, head, rows, ident=f"si_{pos[0]}", src="自己的仿真器")


@gen("si_caps")
def si_caps(pg, pos, kw, cap):
    """@gen si_caps：五只电容的数据，给 src/widgets/si_decap.js 用。"""
    rows = [dict(zip(CAPS[0], r)) for r in CAPS[1:]]
    return data_block("si-caps-data", [{k: v if k in ("name", "label") else float(v) for k, v in r.items()} for r in rows])


# ───────────────────────── SCK 的两棵树，同一把尺子 ─────────────────────────
X0, MM, ROW = 112, 15.4, 32                                             # U1 的右边缘；1 mm 画成多少；两行之间


def one_tree(f: Fig, d: dict, y0: float, title: str) -> float:
    """从左往右画一棵树：横着按毫米，竖着只是为了分开。返回最下面一行的 y。"""
    names = {r[0]: r[1] for r in PINS[1:]}
    kids: dict[str, list] = {}
    for a, b, mm in d["tree"]:
        kids.setdefault(a, []).append((b, mm))

    def size(n):
        return 1 + sum(size(b) for b, _ in kids.get(n, ()))
    for v in kids.values():
        v.sort(key=lambda t: size(t[0]))
    at, free = {}, itertools.count()

    def place(n, mm):
        ys = [place(b, mm + more) for b, more in kids.get(n, ())]
        y = (ys[0] + ys[-1]) / 2 if ys else y0 + 38 + ROW * next(free)
        at[n] = X0 + MM * mm, y
        return y
    start = d["tree"][0][0]
    root = place(start, d["lead"])
    f.text(14, y0 + 8, title, 13.5, "f-ink", anchor="start", weight=700)
    f.box(X0 - 78, root - 21, 78, 42, "U1", "驱动器", role="comb", size=13)
    f.line(X0, root, *at[start], role="gold", width=3)
    segs = sorted(((a, b, mm) for a, v in kids.items() for b, mm in v), key=lambda t: t[1] == "U9")
    for a, b, mm in segs:                                                # 只通到 U9 的那一段最后画，画成红的
        (xa, ya), (xb, yb) = at[a], at[b]
        f.wire((xa, ya), "v", yb, "h", xb, role="hot" if b == "U9" else "gold", arrow=False, width=3, radius=0)
        if b == "U9" and mm > 12:
            f.text((xa + xb) / 2, yb - 12, f"这 {mm:.0f} mm 只通到 U9", 12, "t-hot", weight=650)
    for n, (x, y) in at.items():
        if n not in names:
            continue
        main, end = n in ("U2", "U3"), n not in kids
        f.dot(x, y, "mem" if main else "hot" if n == "U9" else "io", 5.5 if main else 4)
        f.text(x + 11 if end else x, y if end else y + 15, f"{names[n]} {n}", 12.5 if main else 12, "f-ink" if main else "f-ink2",
               anchor="start" if end else "middle", weight=650 if main else None)
    if start != "U1":
        x, y = at[start]
        f.box(x - 21, y - 12, 42, 24, start, role="hot", size=12)
    return max(y for _, y in at.values())


@gen("si_tree")
def si_tree(pg, pos, kw, cap):
    """@gen si_tree :: 图注　　上面是第一次布好的，下面是现在的。"""
    old, new = ask("net.py --net first", [], True), ask("net.py", [], True)
    f = Fig(860, 424)
    y = one_tree(f, old, 12, f"第一次布好，一共 {old['total']:.0f} mm")
    y = one_tree(f, new, y + 40, f"现在的板子，一共 {new['total']:.0f} mm")
    base = y + 34
    f.line(X0, base, X0 + 38 * MM, base, role="io", width=1)
    for mm in range(0, 36, 5):
        f.line(X0 + mm * MM, base, X0 + mm * MM, base + 5, role="io", width=1)
        f.text(X0 + mm * MM, base + 16, str(mm), 11.5, "f-ink2")
    f.text(X0 + 38 * MM + 8, base, "沿着铜离 U1 多少 mm", 12, "f-ink2", anchor="start")
    f.h = base + 28
    for w in f.lint():
        pg.warns.append(f"图 si_tree：{w}")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident="si_tree", src="从板子文件画出")

"""电路板一章的图、表和部件的数据：全部由 pcb/basics 里的程序算出来，这里只负责画和标名字。"""
from __future__ import annotations

import base64
import csv
import json
import zlib
from pathlib import Path

import chart
import markup
import runner
from figlib import Fig
from genlib import chart_figure, escape, gen, need, table

LAB = "pcb/basics"
HERE = Path(__file__).resolve().parents[2] / LAB
CODE = [f"{LAB}/{f}.py" for f in ("bitmap", "gerber", "drill", "etest", "files", "factory", "dfm", "webdata")]
SMALL, BIG = "pcb/flow/out/count4/fab/*", "pcb/flow/out/core/fab/*"


def lab(cmd: str, *more: str) -> runner.Result:
    r = runner.run(f"python3 -B {cmd}", LAB, save=[], scope=[*CODE, SMALL, *more])
    if r.rc:
        raise RuntimeError(f"{cmd} 返回 {r.rc}\n{r.out[-1500:]}")
    return r


def data(what: str, *more: str) -> dict:
    return json.loads(lab(f"webdata.py {what}", *more).out)


def rows(name: str) -> list[dict]:
    with open(HERE / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(t for t in f if not t.startswith("#")))


def drawn(pg, name: str, f: Fig, cap: str, src: str = "") -> str:
    for w in f.lint():
        pg.warns.append(f"图 {name}：{w}")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=name, src=src)


def picture(f: Fig, x, y, w, h, q: dict) -> None:
    f.raw(f'<image x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" href="data:image/png;base64,{q["png"]}"/><rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" class="b-none s-line" stroke-width="1"/>')


# ───────────────────────── 部件用的两块板 ─────────────────────────
@gen("pcb_data")
def pcb_data(pg, pos, kw, cap):
    """两块板每一层的图，压缩以后嵌进页面，给 pcb_view、pcb_plant 用；两个部件共用的 pcb_lib.js 也在这里带上。"""
    pg.widgets.add("pcb_lib")
    out = []
    for board, res in (("count4", 25), ("core", 20)):
        z = zlib.compressobj(9, zlib.DEFLATED, -15)
        raw = lab(f"webdata.py board {board} {res}", *([BIG] if board == "core" else [])).out.encode()
        out.append(f'<script type="text/plain" id="pcb-{board}">{base64.b64encode(z.compress(raw) + z.flush()).decode()}</script>')
    return "".join(out)


# ───────────────────────── 一块板上有什么 ─────────────────────────
@gen("pcb_board")
def pcb_board(pg, pos, kw, cap):
    q = data("pics")["board"]
    f = Fig(860, 408)
    x0, y0, w = 150, 4, 600
    s = w / 42
    picture(f, x0, y0, w, w * 28 / 42, q)

    def mark(side, y, name, sub, at, dy=0.0):
        px, py = x0 + at[0] * s, y0 + (28 - at[1]) * s
        left = side == "L"
        x = x0 - 12 if left else x0 + w + 12
        f.text(x, y, name, 14, anchor="end" if left else "start", weight=700)
        f.text(x, y + 17, sub, 11.5, "f-ink2", anchor="end" if left else "start")
        edge = x0 - 8 if left else x0 + w + 8
        f.raw(f'<path d="M{edge},{y} L{px:.1f},{py:.1f}" class="b-none" style="stroke:var(--fig-bg);stroke-width:4.5"/><path d="M{edge},{y} L{px:.1f},{py:.1f}" class="b-none s-ink" stroke-width="1.6"/>')
        f.raw(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.5" class="b-ink" style="stroke:var(--fig-bg);stroke-width:1.6"/>')
    mark("L", 56, "插件孔", "插针从这里穿过去", (3.4, 23.5))
    mark("L", 128, "过孔", "通到背面的小孔", (6.3, 21.5))
    mark("L", 222, "铺铜", "接地，占满空地", (6.0, 14.0))
    mark("L", 330, "焊盘", "零件焊在金色上", (3.0, 5.7))
    mark("R", 30, "丝印", "零件的编号", (38.6, 25.4))
    mark("R", 104, "走线", "0.2 mm 宽", (35.0, 20.5))
    mark("R", 230, "没有铜", "绿色深一些的地方", (41.8, 11.0))
    mark("R", 330, "阻焊", "一层绿色的漆", (40.6, 3.4))
    return drawn(pg, "pcb_board", f, cap, "factory.py 做出来的")


# ───────────────────────── 分三步画 ─────────────────────────
@gen("pcb_stages")
def pcb_stages(pg, pos, kw, cap):
    pics, out = data("pics")["stages"], lab("compare.py --stages", f"{LAB}/compare.py", f"{LAB}/kicad_svg.py", "pcb/flow/out/count4/layers/*").out
    f = Fig(860, 246)
    for k, (q, name) in enumerate(zip(pics, ("只盖章", "加上画线", "加上填满"))):
        x, w = 4 + k * 290, 272
        picture(f, x, 4, w, w * 28 / 42, q)
        row = ("只盖章[　 ]+差", "盖章、画线[　 ]+差", "填满[　 ]+差")[k]
        off, far = need(out, row + " +([\\d,]+) 个", int), need(out, row + ".*不贴边的 +([\\d,]+)", int)
        f.text(x + w / 2, 204, name, 14, weight=700)
        f.text(x + w / 2, 226, f"和 KiCad 画的差 {off:,} 个像素" if far else f"只差 {off:,} 个，全都贴着边", 12.5, "t-hot" if far else "t-mem", weight=600)
    return drawn(pg, "pcb_stages", f, cap, "gerber.py 读出来的")


# ───────────────────────── 六种事故 ─────────────────────────
@gen("pcb_accidents")
def pcb_accidents(pg, pos, kw, cap):
    f = Fig(860, 540)
    for k, q in enumerate(data("pics")["accidents"]):
        x, y, w = 4 + k % 3 * 290, 4 + k // 3 * 270, 272
        h = w * q["h"] / q["w"]
        picture(f, x, y, w, h, q)
        f.text(x + 2, y + h + 17, q["name"], 14, anchor="start", weight=700)
        say = [t for t, n in ((f"{q['opens']} 个网络断路", q["opens"]), (f"{q['wide']} 个网络短路", q["shorts"])) if n]
        f.text(x + w - 2, y + h + 17, "电气测试：" + ("、".join(say) or "通过"), 12.5, "t-hot" if say else "t-mem", anchor="end", weight=600)
    return drawn(pg, "pcb_accidents", f, cap, "factory.py 做出来的")


# ───────────────────────── 钻偏多少出什么事 ─────────────────────────
@gen("pcb_window")
def pcb_window(pg, pos, kw, cap):
    d = data("window")
    r = d["rows"]
    xs = [f"{q['dx']:.2f}" for q in r]
    svg = chart.line_chart([("铜环缺了口的孔", [q["ring"] for q in r]), ("短路的网络", [q["short"] for q in r]), ("断路的网络", [q["open"] for q in r])], xs, title=f"钻孔往右偏，{d['holes']} 个孔、16 个网络里坏了几个", xlabel="偏了多少 mm", pw=520, h=280)
    return chart_figure(pg, [svg], cap, ["偏了 mm", "铜环缺口的孔", "短路的网络", "断路的网络"], [[x, str(q["ring"]), str(q["short"]), str(q["open"])] for x, q in zip(xs, r)], ident="pcb_window", src="factory.py")


# ───────────────────────── 四家工厂 ─────────────────────────
@gen("pcb_makers")
def pcb_makers(pg, pos, kw, cap):
    """@gen pcb_makers count4 :: 图注"""
    d = data("limits", BIG, f"{LAB}/makers.csv")[pos[0]]
    body = []
    for k, name in d["names"].items():
        cells = [f'<span class="{"no" if k in m["bad"] else ""}">{float(m[k]):.4g}{" ✗" if k in m["bad"] else ""}</span>' for m in d["makers"]]
        body.append([f'<div style="text-align:left">{escape(name)}</div>', f"<b>{d['size'][k]:.3g}</b>", *cells])
    body.append(['<div style="text-align:left">结论</div>', "", *(escape(m["say"]) for m in d["makers"])])
    head = ["最小的地方，mm", f"我们的 {pos[0]}"] + [f'<a href="{escape(m["url"])}">{escape(m["maker"])}</a>' for m in d["makers"]]
    return markup.figure(pg, table(head, body, ".rcccc"), cap, cls="chart", ident=f"pcb_makers_{pos[0]}", src="dfm.py 和 makers.csv", zoom=False)


# ───────────────────────── 铜越厚，线越不能细 ─────────────────────────
@gen("pcb_thick")
def pcb_thick(pg, pos, kw, cap):
    r = rows("thick.csv")
    svg = chart.col_chart([float(q["mm"]) * 1000 for q in r], [f"{float(q['oz']):g} oz" for q in r], title="JLCPCB 两层板：最细的线、最窄的缝，µm", xlabel="外层铜的厚度，1 oz 约 35 µm", pw=420, h=230)
    return chart_figure(pg, [svg], cap, ["外层铜", "约多厚 µm", "线和缝的下限 µm"], [[f"{float(q['oz']):g} oz", f"{float(q['oz']) * 35:.0f}", f"{float(q['mm']) * 1000:.0f}"] for q in r], ident="pcb_thick", src="能力表，2026-12")


# ───────────────────────── 哪个愿望翻几倍 ─────────────────────────
@gen("pcb_price")
def pcb_price(pg, pos, kw, cap):
    r = rows("prices.csv")
    svgs = [chart.hbar_chart([(q["wish"], float(q[k])) for q in r], title=t, unit=" 美元", w=378, vmax=90) for k, t in (("two", "两层板，5 块"), ("four", "四层板，5 块"))]
    base = r[0]
    return chart_figure(pg, svgs, cap, ["愿望", "两层，美元", "是底价的几倍", "四层，美元", "是底价的几倍"],
                        [[escape(q["wish"]), q["two"], f"{float(q['two']) / float(base['two']):.1f}", q["four"], f"{float(q['four']) / float(base['four']):.1f}"] for q in r], ident="pcb_price", src="NextPCB，2026-12")

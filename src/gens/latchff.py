"""“锁存器与触发器”一章的生成器：触发器一家的代码和它们变成的元件；三次扫描的结果画成一张图。"""
import json
import re

import markup
from figlib import Fig
from genlib import GenError, escape, gen, run

LAB = "labs/latchff"
ZOO = [("ff_d", "D"), ("ff_en", "带使能"), ("ff_srst", "带同步复位"), ("ff_arst", "带异步复位"), ("ff_t", "T"), ("ff_jk", "JK"), ("latch_d", "D 锁存器，作对照")]


@gen("latchff_zoo")
def zoo(pg, pos, kw, cap):
    """每一种触发器的代码，下面是 Yosys 把它认成了什么、放进 iCE40 又用了什么。元件来自 cells.py 的输出。"""
    rows = {r["module"]: r for r in json.loads(run("python3 -B cells.py --json", LAB).out)}
    text = (markup.ROOT / LAB / "ffzoo.sv").read_text(encoding="utf-8")
    cards = []

    def chips(items):
        one = lambda x: f'<span>{escape(x["name"])}{" <i>" + escape(x["pins"]) + "</i>" if x.get("pins") else ""} × {x["count"]}</span>'      # noqa: E731
        return "".join(one(x) for x in items)
    for name, title in ZOO:
        m = re.search(rf"^module {name} .*?\n(.*?)^endmodule", text, re.M | re.S)
        if not m or name not in rows:
            raise GenError(f"ffzoo.sv 或 cells.py 里没有 {name}")
        first = text[:m.start(1)].count("\n") + 1
        body = "\n".join(t[4:] for t in m.group(1).rstrip("\n").split("\n"))
        r = rows[name]
        pg.stats["code"] += 1
        wide = ' style="margin:0;min-width:0"'
        cards.append(f'<div class="cheat"{wide}>{markup.code_block(body, "sv", title, first=first, numbers=False, note=name)}'
                     f'<div class="made"><b>Yosys</b>{chips(r["word"])}<i style="flex-basis:100%"></i><b>iCE40</b>{chips(r["ice40"])}</div></div>')
    return ('<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr));gap:18px;margin:22px 0;align-items:start">'
            + "".join(cards) + "</div>")


@gen("latchff_scan")
def scan(pg, pos, kw, cap):
    """同一只触发器，每个门 1、2、3 ns 各扫描一遍。每个小格是一次试验，颜色是 q 采到了什么。"""
    f = Fig(840, 304)
    x0, px = 618, 44                                    # 时钟沿的位置；1 ns 占多少像素
    f.line(x0, 26, x0, 262, role="hot", width=1.8, dash=True)
    f.text(x0, 14, "时钟沿", 12.5, "t-hot", weight=700)
    y = 40
    for gd in (1, 2, 3):
        out = run("make -s sim-dff_ms" + (f" GD={gd}" if gd > 1 else ""), LAB).out
        rows = re.findall(r"^(沿之前|沿之后|正好在沿上)\s*([\d.]*)(?: ns)?\s+(新值|旧值|出错)\s+(新值|旧值|出错)\s*$", out, re.M)
        m = re.search(rf"每个门 {gd} ns：建立时间 ([\d.]+) ns，保持时间 ([\d.]+) ns", out)
        if len(rows) < 10 or not m:
            raise GenError(f"GD={gd} 的扫描结果读不出来\n{out[-600:]}")
        f.text(20, y + 21, f"每个门 {gd} ns", 13.5, "f-ink", anchor="start", weight=700)
        for lane, name in enumerate(("0 变 1", "1 变 0")):
            yy = y + lane * 23
            f.text(172, yy + 10, name, 12, "f-ink2", anchor="end")
            for side, t, a, b in rows:
                off = float(t or 0) * (-1 if side == "沿之前" else 1)
                role = {"新值": "mem", "旧值": "io", "出错": "hot"}[(a, b)[lane]]
                f.raw(f'<rect x="{x0 + off * px - 9:g}" y="{yy:g}" width="18" height="19" rx="3" class="f-{role}" stroke-width="1.4"/>')
                if role == "hot":
                    f.text(x0 + off * px, yy + 9.5, "✗", 12, "t-hot", weight=700)
        su, ho = float(m.group(1)), float(m.group(2))
        f.wire((x0 - su * px, y + 54), "h", x0 + ho * px, both=True, role="hot", width=1.6)
        f.text(x0 + ho * px + 12, y + 54, f"不许变的一段：{su:g} + {ho:g} ns", 12, "t-hot", anchor="start", weight=700)
        y += 76
    for t in range(-9, 5):
        f.text(x0 + t * px, 274, f"{t:+d}" if t else "0", 11, "f-dim", mono=True)
    f.text(190, 274, "ns", 11, "f-dim", anchor="end", mono=True)
    for k, (role, s) in enumerate((("mem", "采到新值"), ("io", "留着旧值"), ("hot", "两头都不是"))):
        f.raw(f'<rect x="{250 + k * 130}" y="288" width="13" height="13" rx="3" class="f-{role}" stroke-width="1.4"/>')
        f.text(270 + k * 130, 295, s, 12, "f-ink2", anchor="start")
    for w in f.lint():
        pg.warns.append(f"图 latchff_scan：{w}")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident="latchff_scan", src="实测数据")

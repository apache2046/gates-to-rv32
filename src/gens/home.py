"""首页的几块：开头、数字、“你会做出什么”。数字从各章构建后留下的统计里取，没有构建过的章不算。"""
from __future__ import annotations

import json
from html import escape

import markup
from env import ROOT
from genlib import gen

STATE = ROOT / "build" / "pages"


def _totals(pg) -> dict[str, int]:
    tot = {"figs": 0, "lab": 0, "run": 0, "ex": 0, "quiz": 0}
    for c in pg.book.chapters:
        f = STATE / f"{c['id']}.json"
        if c["ready"] and f.exists():
            s = json.loads(f.read_text(encoding="utf-8"))["stats"]
            for k in tot:
                tot[k] += s.get(k, 0)
    return tot


@gen("homehero")
def homehero(pg, pos, kw, cap):
    book, t = pg.book, _totals(pg)
    n_ch = sum(c["kind"] == "chapter" for c in book.chapters)
    n_pr = sum(c["kind"] == "project" for c in book.chapters)
    first = book.href("index", "toolbox")
    nums = [(n_ch, "章"), (n_pr, "个项目"), (t["lab"], "个实验"), (t["figs"], "张图"), (t["ex"], "道练习"), (len(book.exercises), "道能自动检查")]
    chips = "".join(f"<span><b>{a}</b>{b}</span>" for a, b in nums)
    names = {c["id"]: [c["label"], c["short"], book.href("index", c["id"])] for c in book.chapters if c["ready"]}
    return f"""<header class="homehero">
<h1>{escape(book.title)}</h1>
<p class="big">{escape(book.subtitle)}。</p>
<p class="lead">写给一个人自学的硬件设计教程。从零开始，全程只用开源工具，在一台普通电脑上就能做完全部实验；每一段输出、每一张波形和版图，都是用随课的代码实际跑出来的。</p>
<div class="cta"><a class="go" href="{first}">从第 1 章开始</a><a class="ghost" id="home-last" href="{first}" hidden></a><a class="ghost" href="{book.href("index", "guide")}">先看学习指南</a></div>
<div class="nums">{chips}</div>
</header>
<script>(function(){{var N={json.dumps(names, ensure_ascii=False)},l;try{{l=localStorage.getItem('svrv.last');}}catch(e){{}}
if(l&&N[l]&&l!=='toolbox'){{var a=document.getElementById('home-last');a.hidden=false;a.href=N[l][2];a.textContent='接着看：'+(N[l][0]?N[l][0]+' ':'')+N[l][1];}}}})();</script>"""


@gen("milestones")
def milestones(pg, pos, kw, cap):
    """七件能拿得出手的东西。图是真实产物的截图；还没有的那一件先只写字。"""
    book = pg.book
    items = [
        ("calc", "七段显示计算器", "学完第二篇", "一块全是组合逻辑的电路，直接点亮四位数码管。26 万种输入全部验收通过。"),
        ("uartcalc", "串口计算器", "学完第三篇", "从串口收进 <code>12*34=</code>，发回 <code>408</code>。五六个模块、三个状态机，第一个完整的系统。"),
        ("pipe2", "五级流水处理器", "学完第五篇", "RV32I，通过官方指令测试和两百个随机程序的逐条对照，再用形式验证查遍从复位起 12 个周期之内的一切可能。"),
        ("linux", "启动 Linux 的片上系统", "学完第七篇", "自己写的 RV32IMAC 核、cache、中断控制器和串口，从复位走到 shell 提示符。"),
        ("board", "FPGA 上的位流", "学完第八篇", "用全开源的流程综合、布局布线、收敛时序，得到能下载到一块几十美元的板子上的文件。"),
        ("gds", "一张可以流片的版图", "学完第十篇", "第五篇做完的五级流水处理器，用 130 nm 开源工艺库做成标准单元，摆放、布线、签核，最后得到 GDS。"),
        ("computer", "一台自己的小电脑", "学完第十一篇", "自己写的处理器、自己画的电路板、自己写的固件，接上屏幕、键盘和存储卡。同一块板今天焊 FPGA，以后可以换成自己的芯片。"),
    ]
    out = []
    for cid, title, when, text in items:
        c = book.by_id[cid]
        pic = next((f for f in (ROOT / f"src/home/{cid}.webp", ROOT / f"src/home/{cid}.png") if f.exists()), None)
        art = ""
        if pic:
            (ROOT / "book" / "img").mkdir(parents=True, exist_ok=True)
            (ROOT / "book" / "img" / f"home-{pic.name}").write_bytes(pic.read_bytes())
            art = f'<img src="book/img/home-{pic.name}" alt="{escape(title)}" loading="lazy">'
        tag, href = ("a", f' href="{book.href("index", cid)}"') if c["ready"] else ("div", "")
        last = " wide" if cid == items[-1][0] and len(items) % 3 == 1 else ""                 # 剩下孤零零一张：让它占满一行
        out.append(f'<{tag} class="ms{last}"{href}>{art}<small>{when}</small><b>{title}</b><p>{text}</p></{tag}>')
    return f'<div class="milestones">{"".join(out)}</div>'


@gen("zoom")
def zoom(pg, pos, kw, cap):
    """从一个原子到一台电脑：八张没有文字的立体图，一张比一张大。图由 dev/home_zoom.py 从各章的三维图里裁出来；还没有的先不出现。"""
    book = pg.book
    items = [("atom", "silicon", "silicon", "硅原子", "相邻两个隔 0.24 纳米"), ("fet", "silicon", "mosfet", "一只晶体管", "沟道长 0.15 微米"), ("inv", "tapeout", "", "一个反相器", "高 2.72 微米"),
             ("count", "gds", "", "一个八位计数器", "边长约 50 微米"), ("die", "padring", "", "整颗芯片", "边长 2.4 毫米"), ("pack", "package", "", "装进封装", "边长 7 毫米"),
             ("board", "pcblayout", "", "焊上电路板", "长 90 毫米"), ("desk", "computer", "", "一台小电脑", "接上屏幕和键盘")]
    out = []
    for name, cid, anchor, title, size in items:
        f, c = ROOT / f"src/home/zoom-{name}.webp", book.by_id[cid]
        if not f.exists() or not c["ready"]:
            continue
        (ROOT / "book/img").mkdir(parents=True, exist_ok=True)
        (ROOT / f"book/img/zoom-{name}.webp").write_bytes(f.read_bytes())
        out.append(f'<a class="zm" href="{book.href("index", cid)}{"#" + anchor if anchor else ""}"><span><img src="book/img/zoom-{name}.webp" alt="{title}" loading="lazy"></span><b>{title}</b><small>{size}</small></a>')
    return f'<div class="zoom">{"".join(out)}</div>'


@gen("home_layers")
def home_layers(pg, pos, kw, cap):
    """一章里固定有哪些东西：给第一次来的人看的说明。"""
    rows = [("实验", "一步一条命令，页面上有实测输出可以对照"), ("先猜后看", "先写下预计，再展开答案"), ("故意写错的版本", "看哪种检查抓得住它，哪种漏掉"),
            ("自动检查的练习", "提示分层展开，通过后网页上打勾"), ("自测和自查", "答完立刻看解析；说得出、做得到才打勾"), ("复习卡片", "隔 1、2、4、8、16 天再见一次")]
    return '<div class="layers">' + "".join(f"<div><b>{a}</b><span>{markup.inline(b, pg)}</span></div>" for a, b in rows) + "</div>"

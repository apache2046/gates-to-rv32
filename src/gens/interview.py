"""附录“自测题”：题库在 labs/interview/questions.txt（写法见文件开头），这里把它变成按组折叠的题目。

    @gen interview_map              十四组的总表：每组几题、几道高频、学完哪一篇来做
    @gen interview_group A          一组题。每题一个 <details class="iv">，ivdrill 部件从页面上直接取题，不另存一份
"""
from __future__ import annotations

import re
from pathlib import Path

import markup
from genlib import gen, table

ROOT = Path(__file__).resolve().parents[2]
BANK = ROOT / "labs" / "interview" / "questions.txt"
HOT = 8                       # 20 份资料里有几份问到，就算高频
SOURCES = 20
HEAD = re.compile(r"^\? (\d+) (\d+) ([a-z0-9_,]+) :: (.+)$")

# 组字母 → (名字, 学完哪几篇再来：part 的 id)
GROUPS = {
    "A": ("数字电路基础", ("start", "comb")), "B": ("语言", ("comb", "seq")), "C": ("时序逻辑与手写代码", ("seq",)), "D": ("存储器与 FIFO", ("seq",)),
    "E": ("跨时钟域与复位", ("chip",)), "F": ("时序", ("seq", "chip")), "G": ("功耗", ("chip",)), "H": ("综合、测试与版图", ("chip",)),
    "I": ("总线", ("soc",)), "J": ("体系结构", ("cpu", "uarch")), "K": ("验证", ("verif",)), "L": ("工具与沟通", ()),
    "M": ("器件、工艺与封装", ("device", "board")), "N": ("电路板与信号", ("board",))}

CSS = """<style>
.iv{border:1px solid var(--line);border-radius:10px;margin:8px 0;background:var(--paper)}
.iv>summary{display:flex;gap:12px;align-items:baseline;padding:8px 16px 8px 10px;cursor:pointer;list-style:none;font-size:15.4px;line-height:1.65}
.iv>summary::-webkit-details-marker{display:none}
.iv>summary>b{flex:none;font:600 12.5px var(--mono);color:var(--ink3);width:2.6em;text-align:right}
.iv>summary>.t{flex:1;font-weight:560}
.iv>summary>.hot{flex:none;font-size:12px;font-weight:650;color:var(--copper-ink);background:var(--copper-bg);border-radius:6px;padding:0 8px;line-height:1.75}
.iv>summary:hover>.t{color:var(--accent-ink)} .iv[open]>summary{border-bottom:1px solid var(--line2)}
.iv.weak>summary>b{color:var(--hot)} .iv.weak>summary>b::after{content:" ●"} .iv.good>summary>b{color:var(--mem)} .iv.good>summary>b::after{content:" ✓"}
.iv>.in{padding:2px 20px 12px 56px} .iv .fu{margin:12px 0 6px;border-left:3px solid var(--accent-line);padding-left:14px}
.iv .fu>summary{cursor:pointer;font-weight:620;color:var(--ink2);list-style:none} .iv .fu>summary::-webkit-details-marker{display:none}
.iv .fu>summary::before{content:"追问";font-size:12.5px;font-weight:700;color:var(--accent-ink);margin-right:9px} .iv .fu[open]>summary{color:var(--ink)}
.iv .ch{margin:10px 0 0;font-size:13.8px;color:var(--ink3)}
.ivd .dots{display:flex;gap:8px} .ivd .dots button{width:32px;height:32px;border-radius:9px;border:1.5px solid var(--line);background:var(--paper2);color:var(--ink2);font:700 14px var(--mono);cursor:pointer}
.ivd .dots button.cur{border-color:var(--accent);color:var(--accent-ink)} .ivd .dots button.good{background:var(--mem-bg);border-color:var(--mem);color:var(--mem)} .ivd .dots button.weak{background:var(--hot-bg);border-color:var(--hot);color:var(--hot)}
.ivd .face{min-height:150px;margin:14px 0;padding:18px 24px;border:1px solid var(--line);border-radius:14px;background:var(--paper2)}
.ivd .face .from{font-size:13px;color:var(--ink3);margin:0 0 6px} .ivd .face .ask{font-size:17.5px;font-weight:640;line-height:1.7;margin:0}
.ivd .face .a{margin-top:14px;padding-top:6px;border-top:1px solid var(--line)} .ivd .face .fu{margin:12px 0 6px;border-left:3px solid var(--accent-line);padding-left:14px} .ivd .face .fu>summary{cursor:pointer;font-weight:620;list-style:none}
.ivd .face .fu>summary::before{content:"追问";font-size:12.5px;font-weight:700;color:var(--accent-ink);margin-right:9px} .ivd .face .ch{font-size:13.8px;color:var(--ink3)}
.ivd .acts{display:flex;flex-wrap:wrap;gap:10px;align-items:center;min-height:36px} .ivd .acts .sp{flex:1} .ivd button.no{border-color:var(--hot);color:var(--hot)} .ivd button.yes{border-color:var(--mem);color:var(--mem)}
.ivd .sum li{margin:3px 0} .ivd label.ck{font:500 13.5px var(--font);color:var(--ink2);display:inline-flex;gap:7px;align-items:center}
@media(max-width:980px){.iv>.in{padding:2px 14px 12px 14px}}
</style>"""


def load() -> dict[str, list[dict]]:
    """读题库。格式不对就停下来，指出是哪一行。"""
    groups: dict[str, list[dict]] = {}
    items: list[dict] = []
    cur, part = None, None
    for i, line in enumerate(BANK.read_text(encoding="utf-8").split("\n"), 1):
        if re.fullmatch(r"@[A-Z]", line):
            items = groups.setdefault(line[1], [])
            cur = None
        elif line.startswith("? "):
            m = HEAD.match(line)
            if not m or not groups:
                raise ValueError(f"questions.txt:{i} 这一行不是“? 题号 份数 章,章 :: 题目”：{line[:60]}")
            cur = {"n": int(m.group(1)), "hits": int(m.group(2)), "ch": m.group(3).split(","), "q": m.group(4), "a": [], "fq": "", "fa": []}
            items.append(cur)
            part = "a"
        elif cur is not None and line.startswith("> "):
            if cur["fq"]:
                raise ValueError(f"questions.txt:{i} 第 {cur['n']} 题有两个追问")
            cur["fq"], part = line[2:], "fa"
        elif cur is not None:
            cur[part].append(line)
    flat = [x for g in groups.values() for x in g]
    for k, x in enumerate(flat, 1):
        if x["n"] != k or not "".join(x["a"]).strip() or not x["fq"] or not "".join(x["fa"]).strip():
            raise ValueError(f"questions.txt 第 {x['n']} 题：题号要连续，要点、追问、追问的要点都要有")
    if list(groups) != list(GROUPS):
        raise ValueError(f"questions.txt 里的组是 {list(groups)}，应当是 {list(GROUPS)}")
    return groups


@gen("interview_group")
def interview_group(pg, pos, kw, cap):
    g = pos[0]
    out = []
    if not getattr(pg, "_iv_css", False):
        pg._iv_css = True
        out.append(CSS)
    for x in load()[g]:
        hot = f'<span class="hot" data-tip="{SOURCES} 份公开的题集和面经里，有 {x["hits"]} 份问到这个话题">高频</span>' if x["hits"] >= HOT else ""
        links = "、".join(pg.book.xref(pg, c, "", None) for c in x["ch"])
        out.append(f'<details class="iv" id="q-{x["n"]}" data-n="{x["n"]}" data-g="{g}" data-f="{x["hits"]}"><summary><b>{x["n"]}</b><span class="t">{markup.inline(x["q"], pg)}</span>{hot}</summary>'
                   f'<div class="in"><div class="body">{markup.blocks(x["a"], pg)}</div>'
                   f'<details class="fu"><summary>{markup.inline(x["fq"], pg)}</summary>{markup.blocks(x["fa"], pg)}</details>'
                   f'<p class="ch">细讲在 {links}</p></div></details>')
    return "\n".join(out)


@gen("interview_map")
def interview_map(pg, pos, kw, cap):
    """总表。每组的题数和高频题数从题库里数。"""
    bank, rows = load(), []
    parts = {p["id"]: p for p in pg.book.parts}
    for g, (name, after) in GROUPS.items():
        items = bank[g]
        where = "、".join(f'第{parts[p]["no"]}篇' for p in after) if after else "随时"
        rows.append([f'<a href="#g-{g.lower()}">{g}　{name}</a>', str(len(items)), str(sum(x["hits"] >= HOT for x in items)) if any(x["hits"] for x in items) else "没有统计", f"{items[0]['n']} – {items[-1]['n']}", where])
    flat = [x for g in bank.values() for x in g]
    rows.append(["<b>合计</b>", f"<b>{len(flat)}</b>", f'<b>{sum(x["hits"] >= HOT for x in flat)}</b>', "", ""])
    return table(["组", "题数", "其中高频", "题号", "学完哪一篇再来做"], rows, ".rrc.")

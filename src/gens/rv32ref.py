"""附录《RV32 指令卡》的生成器：内容和核对都在 tools/isacards.py，这里只负责画成网页。"""
from __future__ import annotations

import re
from html import escape

import isacards as ic
import markup
import rvasm
import rvsim
from env import ROOT
from genlib import GenError, code, gen, table

CSS = ROOT / "src" / "widgets" / "rv32ref.css"
# 字段在图上的颜色，和书里别处一致：rd 是写入的寄存器，rs1、rs2 是读出的，立即数一种颜色，决定“是哪条指令”的位一种颜色
ROLE = [(r"^(rd|rd'|rd/rs1|rd'/rs1')$", "seq"), (r"^rs1", "comb"), (r"^rs2", "data"), (r"^(aq|rl|fm|pred|succ|csr)$", "gold"), (r"imm|shamt", "gold")]


def role(label: str, lo: int) -> str:
    return next((r for rx, r in ROLE if re.search(rx, label)), "io" if lo == 0 else "ctl")


def encoding(card: ic.Card) -> str:
    """编码条：固定的位写出 0 和 1，其余写字段名；宽度和位数成比例。"""
    out = []
    for hi, lo, name in ic.tidy(card.code) if card.kind != "C" else card.code.parts:
        n = hi - lo + 1
        label = ic.LABELS.get(name, name)
        text = escape(label) if label else f"{card.code.match >> lo & (1 << n) - 1:0{n}b}"
        what = f"第 {hi} 位" if hi == lo else f"第 {hi} – {lo} 位"
        out.append(f'<span class="r-{role(label, lo)}{"" if label else " fx"}" style="flex:{n} 1 0" data-b="{hi},{lo}" data-l="{escape(label)}" title="{what}">{text}</span>')
    return f'<div class="bar" data-n="{8 * card.code.size}">{"".join(out)}</div>'


def meaning(card: ic.Card) -> str:
    if card.kind == "C":
        return f'<div class="mean">等于 {code(card.meaning)}</div>'
    if card.meaning.startswith("@"):
        return f'<div class="mean">{escape(card.meaning[1:])}</div>'
    return '<div class="mean">' + " ".join(f'<code>{escape(s.strip())}</code>' for s in card.meaning.split(";")) + "</div>"


def one(card: ic.Card, pg) -> str:
    raw = ic.assemble(card.example)
    words = f"{card.name} {card.operands} {card.ext} {card.shape} {card.meaning} {card.note} {card.limits} {next(g[1] for g in ic.GROUPS if g[0] == card.group)}"
    note = "。".join(x.rstrip("。") for x in (card.limits, card.note) if x)
    return (f'<article class="ic" id="i-{card.name.replace(".", "-")}" data-n="{card.name}" data-k="{escape(re.sub("[`*@]", "", words).lower())}" data-c="{card.code.mask},{card.code.match},{card.code.size}" '
            f'data-o="{escape(card.operands)}" data-x="{card.ext.lower()}">'
            f'<header><b>{card.name}</b><span>{escape(card.operands)}</span><i>{card.shape}</i></header>{encoding(card)}{meaning(card)}'
            f'<div class="eg"><code>{escape(card.example)}</code><code class="hx">{raw:0{2 * card.code.size}x}</code></div>'
            + (f"<p>{markup.inline(note + '。', pg)}</p>" if note else "") + "</article>")


@gen("rv32ref_cards")
def cards(pg, pos, kw, cap):
    """@gen rv32ref_cards 组名：这一组的全部卡片。"""
    group = pos[-1]
    mine = [c for c in ic.by_name().values() if c.group == group]
    if not mine:
        raise GenError(f"没有 {group} 这一组；有 {' '.join(g[0] for g in ic.GROUPS)}")
    pg.rv32ref_shown = getattr(pg, "rv32ref_shown", set()) | {group}
    return f'<div class="ic-grid" data-g="{group}">' + "".join(one(c, pg) for c in mine) + "</div>"


@gen("rv32ref_filter")
def filter_box(pg, pos, kw, cap):
    pg.widgets.add("rv32ref")
    pg.stats["widget"] += 1
    return (f"<style>{CSS.read_text(encoding='utf-8')}</style>"
            '<div class="widget icf" data-w="rv32ref" data-args="{}"><div class="w-body"><noscript>查询框需要浏览器开启 JavaScript；下面的卡片照样能看。</noscript></div></div>')


@gen("rv32ref_pseudo")
def pseudo(pg, pos, kw, cap):
    rows = []
    for title, items in ic.PSEUDO_USE.items():
        for k, (text, use) in enumerate(items):
            words = ic.expand_pseudo(text)
            real = [ic.pseudo_text(w, 4 * i) for i, w in enumerate(words)]
            rows.append([f"<b>{title}</b>" if k == 0 else "", nowrap(text), "<br>".join(nowrap(t) for t in real), "<br>".join(f'<code class="hx">{w:08x}</code>' for w in words), markup.inline(use, pg)])
    return table(["", "写法", "展开成", "机器码", "用途"], rows, cls="icp")


def nowrap(t: str) -> str:
    return f'<code class="nb">{escape(t)}</code>'


@gen("rv32ref_regs")
def registers(pg, pos, kw, cap):
    return table(["编号", "名字", "用途", "调用函数之后还在吗"], [[nowrap(a), nowrap(b), markup.inline(c, pg), d] for a, b, c, d in ic.REGISTERS_USE], align="...c", cls="icr")


@gen("rv32ref_csrs")
def csrs(pg, pos, kw, cap):
    """编号来自官方数据，复位值和能写的位在模拟器上量出来。"""
    measured, rows = ic.measure_csrs(), []
    for name, (use, fields) in ic.CSR_USE.items():
        reset, writable = measured[name]
        num = rvsim.CSR_NUMBERS[name]
        parts = "".join(f"<br><b>{f}</b> {f'[{hi}:{lo}]' if hi != lo else f'[{lo}]'}　{markup.inline(what, pg)}" for f, hi, lo, what in fields)
        can = "只读" if num >> 10 == 3 else "写了没用" if writable == 0 else "全部 32 位" if writable == 0xFFFF_FFFF else f'<code class="hx">{writable:08x}</code>'
        rows.append([f'<code class="hx">0x{num:03X}</code>', nowrap(name), markup.inline(use, pg) + parts, f'<code class="hx">{reset:08x}</code>', can])
    return table(["编号", "名字", "用途和各段", "复位值", "能写的位"], rows, cls="icc")


@gen("rv32ref_causes")
def causes(pg, pos, kw, cap):
    official, rows = ic.official_causes(), []
    for n, (name, when, tval, *_) in ic.CAUSE_USE.items():
        cause, got, _, _ = ic.measure_cause(n)
        if cause != n:
            raise GenError(f"异常 {n}：量出来的 mcause 是 {cause}")
        rows.append([str(n), name, f"<span class='en'>{official[n]}</span>", markup.inline(when, pg), tval if tval == "0" else f'{tval}，例如 <code class="hx">{got:08x}</code>'])
    return table(["编号", "名字", "英文", "什么时候", "<code>mtval</code> 里是"], rows, align="r", cls="ict")


@gen("rv32ref_irqs")
def irqs(pg, pos, kw, cap):
    """先响应谁不是写死的：三种中断同时请求，在模拟器上看次序。"""
    rank = dict(zip(ic.irq_order(), ("最先", "其次", "最后")))
    return table(["编号", "<code>mcause</code>", "名字", "谁发出的", "同时来了，先响应谁"], [[str(n), f'<code class="hx">{1 << 31 | n:08x}</code>', a, markup.inline(b, pg), rank[n]] for n, (a, b) in ic.IRQ_USE.items()], align="r", cls="ict")


@gen("rv32ref_spec")
def spec(pg, pos, kw, cap):
    rows = [[code(ext) if ext != "特权级" else ext, f'<a href="{ic.SITE}{page}">{where}</a>', version] for ext, (where, version, page) in ic.CHAPTER.items()]
    return table(["扩展", "在规范的哪一节", "版本"], rows)


@gen("rv32ref_count")
def count(pg, pos, kw, cap):
    """一句话的统计，同时核对：每一组卡片都放在了页面上。"""
    every = ic.by_name()
    ext = {}
    for c in every.values():
        ext[c.ext] = ext.get(c.ext, 0) + 1
    left = {g[0] for g in ic.GROUPS} - getattr(pg, "rv32ref_shown", set())
    if left:
        raise GenError(f"这几组卡片没有放在页面上：{' '.join(sorted(left))}")
    if {n for n in rvasm.OPCODES if not re.search(r"\.(aq|rl|aqrl)$", n)} - set(every) - {"fence.tso", "pause"}:
        raise GenError("汇编器认得的指令里，有的没有卡片")
    return f"<p>一共 {len(every)} 张卡片：" + "，".join(f"{k} {v} 条" for k, v in ext.items()) + "。</p>"

"""项目 3 抓虫大赛（bughunt）的生成器：计分板对照表、最短激励的长度、每个错误被谁抓住、错误版本差在哪几行。数据全部来自裁判的真实运行和随课的代码。"""
from __future__ import annotations

import difflib
import importlib.util
import re

import chart
import runner
from genlib import chart_figure, escape, gen, need, run, table
from hilite import highlight

LAB = "labs/bughunt"
NOS = [f"{i:02d}" for i in range(1, 13)]
# (短名, 说明, 命令, 测试台)。命令和正文里展示的是同一条，结果共用；参考答案的三行取自同一次 ex-bughunt SOL=1
SOL = "make ex-bughunt SOL=1"
WAYS = [("普通", "普通的测试台：七项功能各试一遍", "make judge TB=naive/tb_naive.sv", "naive/tb_naive.sv"),
        ("定向", "定向：照测试计划，16 条逐条测", SOL, "sol/bughunt/tb_directed.sv"),
        ("均匀随机", "随机：参考模型，每一位均匀随机", "make judge TB=sol/bughunt/tb_random.sv PLUS=+uniform", "sol/bughunt/tb_random.sv"),
        ("加旋钮", "随机：加上旋钮", "make judge TB=sol/bughunt/tb_random.sv PLUS=+short", "sol/bughunt/tb_random.sv"),
        ("加长跑", "随机：旋钮，再加长跑场景", SOL, "sol/bughunt/tb_random.sv"),
        ("形式·复位", "形式：从复位出发，12 个沿以内", "", ""),
        ("形式·任意", "形式：再加上从任意状态出发", SOL, "sol/bughunt/hunt.sby"),
        ("cocotb", "cocotb：Python 写的参考模型", "make judge TB=sol/cocotb/test_model.py", "sol/cocotb/test_model.py")]


def depths() -> dict[str, int | None]:
    r = run("make -s depth", LAB, deps=[f"{LAB}/sol/bughunt/*"])
    out = {}
    for no in NOS:
        m = re.search(rf"{no} 号\s+(\d+) 个时钟沿(以内)?", r.out)
        if not m:
            raise RuntimeError(f"make depth 的输出里没有 {no} 号")
        out[no] = None if m.group(2) else int(m.group(1))
    return out


def score(cmd: str, bench: str) -> dict[str, bool]:
    """哪几号被抓住了。没有命令的那一行（只从复位出发的形式验证）用 make depth 的结果。"""
    if not cmd:
        return {no: d is not None for no, d in depths().items()}
    out = run(cmd, LAB, ok=None).out                # 分数不够时退出码不是 0，这里只看计分板
    part = need(out, rf"^{re.escape(bench)}（.*?抓住 \d+ / 12", cast=None, group=0, flags=re.M | re.S)
    if "甲 放行   乙 放行" not in part:
        raise RuntimeError(f"{bench} 没有放行正确的设计：\n{part}")
    return {no: need(part, rf"\b{no} ([✓·])", cast=None) == "✓" for no in NOS}


@gen("bughunt_board")
def board(pg, pos, kw, cap):
    """每种办法一行，十二个错误版本各一列。"""
    rows = []
    for _, what, cmd, bench in WAYS:
        got = score(cmd, bench)
        rows.append([what] + ['<span class="yes">✓</span>' if got[no] else '<span class="no">✗</span>' for no in NOS] + [f"<b>{sum(got.values())}</b>"])
    return table(["测试台"] + NOS + ["抓住"], rows, align="." + "c" * 12 + "r")


@gen("bughunt_who")
def who(pg, pos, kw, cap):
    """某一号被哪几种办法抓住了：@gen bughunt_who 07"""
    no = pos[0]
    bits = []
    for name, _, cmd, bench in WAYS:
        ok = score(cmd, bench)[no]
        bits.append(f'<span style="white-space:nowrap;color:var(--{"mem" if ok else "ink3"});font-weight:{650 if ok else 400}">{"✓" if ok else "✗"} {name}</span>')
    return '<p style="font-size:14px"><b>谁抓住了它</b>　' + "　".join(bits) + "</p>"


@gen("bughunt_depth")
def depth(pg, pos, kw, cap):
    """离复位最少几个时钟沿。06 号在 12 个沿以内没有办法，不画。"""
    d = depths()
    shown = [no for no in NOS if d[no]]
    longest = need(run("make -s trace-06", LAB), r"用了 (\d+) 个时钟沿", int)
    c = chart.col_chart([d[no] for no in shown], shown, title="从复位起，最少过几个时钟沿就能看出错", xlabel="错误版本的编号", unit=" 个沿", pw=520, h=236, vmax=8)
    rows = [[f"{no} 号", str(d[no]) if d[no] else f"{longest}（手算；求解器查过 12 个沿以内没有）"] for no in NOS]
    return chart_figure(pg, [c], cap, ["版本", "时钟沿"], rows, ident="bughunt_depth", src="求解器 + make trace-06")


# ─────────────────────────────── 错误版本和正确的设计差在哪几行 ───────────────────────────────
def bare(text: str) -> list[str]:
    """去掉注释。用的就是生成错误版本的那个函数，两边才对得上。"""
    spec = importlib.util.spec_from_file_location("bughunt_make_bugs", runner.ROOT / LAB / "golden" / "make_bugs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.strip_comments(text).rstrip("\n").split("\n")


def tokens(line: str) -> list[str]:
    return re.findall(r"\d*'\w+|\$?\w+|\s+|[<>=!&|~+\-]+|.", line)


def mark(line: str, other: str | None) -> str:
    """给一行代码上色；和另一边对应的那一行相比，不同的词加粗并画线。"""
    if other is None:
        return highlight(line, "sv")
    a, b, out = tokens(line), tokens(other), []
    for op, i, j, _, _ in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        part = "".join(a[i:j])
        core = part.strip()
        if op == "equal" or not core:
            out.append(highlight(part, "sv"))
        else:                                       # 线只画在字下面，不画在前后的空格下面
            head, tail = part[:len(part) - len(part.lstrip())], part[len(part.rstrip()):]
            out.append(f'{head}<b style="text-decoration:underline;text-decoration-thickness:2px;text-underline-offset:4px">{highlight(core, "sv")}</b>{tail}')
    return "".join(out)


@gen("bughunt_diff")
def diff(pg, pos, kw, cap):
    """@gen bughunt_diff 07 ctx=1：只列不同的行，红的来自错误版本，绿的来自正确的设计；ctx 是每处改动前面带几行不变的代码。"""
    no, ctx = pos[0], int(kw.get("ctx", 0))
    good = bare((runner.ROOT / LAB / "golden" / "ptimer.sv").read_text(encoding="utf-8"))
    bad = (runner.ROOT / LAB / "bugs" / f"{no}.sv").read_text(encoding="utf-8").rstrip("\n").split("\n")[1:]      # 第一行是“第 NN 号版本”
    rows: list[tuple[str, str, str | None]] = []                            # (same | bad | good, 这一行, 另一边对应的那一行)
    for op, i, j, k, m in difflib.SequenceMatcher(None, bad, good, autojunk=False).get_opcodes():
        if op == "equal":
            rows += [("same", t, None) for t in bad[i:j]]
        else:
            pair = j - i == m - k
            rows += [("bad", t, good[k + n] if pair else None) for n, t in enumerate(bad[i:j])]
            rows += [("good", t, bad[i + n] if pair else None) for n, t in enumerate(good[k:m])]
    changed = [n for n, r in enumerate(rows) if r[0] != "same"]
    if not changed:
        raise RuntimeError(f"{no} 号和正确的设计一模一样")
    keep = set(changed)
    for n in changed:                               # 往上带几行不变的代码，碰到空行就停
        for x in range(n - 1, max(-1, n - ctx - 1), -1):
            if not rows[x][1].strip():
                break
            keep.add(x)
    keep = sorted(keep)
    indent = min(len(rows[n][1]) - len(rows[n][1].lstrip()) for n in keep if rows[n][1].strip())
    body, last = [], None
    for n in keep:
        kind, text, other = rows[n]
        if last is not None and n > last + 1:
            body.append('<span style="color:var(--ink3)">　⋮</span>')
        last = n
        name, role = {"bad": (f"{no} 号", "hot"), "good": ("正确的", "mem"), "same": ("", "")}[kind]
        tag = f'<span class="ln" style="width:3.6em;opacity:1;text-align:left;font-weight:600;color:var(--{role or "ink3"})">{escape(name)}</span>'
        line = tag + (mark(text[indent:], other[indent:] if other is not None else None) or " ")
        body.append(f'<span class="hl" style="background:var(--{role}-bg);box-shadow:-16px 0 0 var(--{role}-bg),16px 0 0 var(--{role}-bg)">{line}</span>' if role else line)
    pg.stats["code"] += 1
    return (f'<div class="code"><div class="bar"><span class="file">bugs/{no}.sv</span><span class="note">和正确的设计不同的地方</span><span class="lang">SystemVerilog</span></div>'
            f'<pre><code>{chr(10).join(body)}</code></pre></div>')

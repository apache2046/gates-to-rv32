"""iss 一章的生成器：错误检出表、模拟器的速度、C 和指令的对照、段的布局、指令构成。全部来自 labs/iss 里的实际运行。"""
from __future__ import annotations

import json
import re

import chart
import hilite
import markup
from env import ROOT
from figlib import Fig
from genlib import GenError, chart_figure, code, data_block, escape, gen, run, table

LAB = ROOT / "labs" / "iss"


def last_json(cmd: str):
    return json.loads(run(cmd, "labs/iss", deps=["labs/iss/sol"]).out.strip().split("\n")[-1])


# ─────────────────────────────── 三种检查各抓得住什么 ───────────────────────────────
@gen("iss_mutants")
def mutants(pg, pos, kw, cap):
    rows = last_json("make -s mutants JSON=1")
    n = [sum(bool(r[k]) for r in rows) for k in (1, 2, 3)]
    if [len(rows), *n] != [18, 18, 11, 12]:
        raise GenError(f"iss_mutants：{len(rows)} 处错误，各抓住 {n}，和正文的数字对不上")
    yes, no = '<b style="color:var(--mem)">✓</b>', '<span style="color:var(--hot);font-weight:700">漏过</span>'
    body = [[escape(what), *(yes if s else no for s in seen)] for what, *seen in sorted(rows, key=lambda r: (bool(r[2]), bool(r[3])))]
    body.append([f"<b>一共 {len(rows)} 处</b>", *(f"<b>{k}</b>" for k in n)])
    return table(["故意改错的地方", "这一步的小检查", "41 个官方测试", "12 个随机程序"], body, align=".ccc")


@gen("iss_speed")
def speed(pg, pos, kw, cap):
    rows = last_json("make -s speed SOL=1 JSON=1")
    rate, calls = [r[1] for r in rows], [r[2] for r in rows]
    if len(rows) != 4 or not (rate[3] > 100 * rate[0] and rate[2] < rate[0] and rate[3] > 5e7):
        raise GenError(f"iss_speed：{rows} 和正文的说法对不上")

    def per_second(r):
        return f'<span style="white-space:nowrap">{f"{r / 1e8:.1f} 亿条" if r > 1e8 else f"{r / 1e4:.0f} 万条"}</span>'

    def wait(r):
        t = 1e9 / r
        return f"{t:.0f} 秒" if t < 90 else f"{t / 60:.0f} 分钟"
    how = [f"执行一条指令，平均要调用 {calls[0]:.0f} 次 Python 函数", f"译码结果记下来重复用，平均 {calls[1]:.0f} 次；但每条都要填一份退休记录", "由形式化规范自动生成，每一步都照着定义算，图的是一字不差", "编译成本机的机器码，类型和函数都事先定好了"]
    return table(["模拟器", "每秒执行", "执行 10 亿条要", "快慢的原因"], [[escape(n), per_second(r), wait(r), h] for (n, r, _), h in zip(rows, how)], align=".rr.")


# ─────────────────────────────── C 和指令 ───────────────────────────────
def c_functions(name: str) -> dict[str, tuple[int, list[str]]]:
    """C 源文件里的每个函数：名字 → (第一行的行号, 各行)。函数从顶格的一行开始，到单独的 } 为止。"""
    lines = (LAB / "c" / name).read_text(encoding="utf-8").split("\n")
    out, i = {}, 0
    while i < len(lines):
        m = re.match(r"\w[\w ]*[ *](\w+)\(.*\)$", lines[i])
        if m and lines[i + 1] == "{":
            j = lines.index("}", i)
            out[m.group(1)] = (i + 1, lines[i:j + 1])
            i = j
        i += 1
    return out


def pre(text: str, lang: str) -> str:
    return f'<pre style="margin:0;font-size:12.6px;line-height:1.55">{hilite.highlight(text, lang)}</pre>'


@gen("iss_idioms")
def idioms(pg, pos, kw, cap):
    out = run("make -s asm-idioms", "labs/iss").out
    asm: dict[str, list[str]] = {}
    for line in out.split("\n"):
        m = re.match(r"^(\w+):$", line)
        if m:
            now = asm.setdefault(m.group(1), [])
        elif line.strip():
            now.append(re.sub(r"^\t(\S+)\t?(.*)$", lambda m: f"        {m.group(1):<5} {m.group(2)}".rstrip(), line.replace(",", ", ").rstrip()) if line[0] == "\t" else line)
    src = c_functions("idioms.c")
    notes = [("if_else", "条件反着写：`a > b` 不成立就跳。`b` 已经提前放进 `a0`，所以 `else` 那一支什么都不用做"),
             ("for_loop", "先判断一次 `n` 是不是大于 0，再进 `do … while`，每一圈只有一条分支"),
             ("array", "和上一章手写的一样：下标乘 4，加起点，取数"),
             ("field", "成员的偏移 2 和 4 直接写在取数指令里；`short` 用 `lh`"),
             ("call", "`y` 过了调用还要用，搬进 `s0`；`s0` 是别人的，先存后还"),
             ("logic", "两个条件都先算成 0 或 1，再 `or` 起来，一条分支都没有")]
    joined = {k: "\n".join(asm[k]) for k, _ in notes}
    for fn, must in (("if_else", "ble"), ("for_loop", "bne"), ("array", "slli"), ("field", "lh"), ("call", "sw    s0"), ("logic", "seqz")):
        if must not in joined[fn]:
            raise GenError(f"iss_idioms：{fn} 里没有 {must}\n{joined[fn]}")
    head = {"field": "struct item { char kind; short count; int price; };\n\n"}
    return table(["C", "GCC 给出的指令（-O1）", "看什么"],
                 [[pre(head.get(k, "") + "\n".join(src[k][1]), "c"), pre(joined[k], "asm"), markup.inline(why, pg)] for k, why in notes])


@gen("iss_cview")
def cview(pg, pos, kw, cap):
    """每个函数、每种优化级别：C 的各行，以及每条指令来自哪一行（编译器自己记录的行号）。"""
    src, data = c_functions("idioms.c"), []
    views: dict[str, dict[str, list]] = {k: {} for k in src}
    for opt in ("-O0", "-O1", "-O2"):
        text = run(f"make -s lines-idioms OPT={opt}", "labs/iss").out
        fn, line, addr_line = None, 0, {}
        rows: list[list] = []
        for t in text.split("\n"):
            m = re.match(r"^[0-9a-f]{8} <(\w+)>:$", t)
            if m and m.group(1) in src:
                fn, rows = m.group(1), []
                views[fn][opt] = rows
                continue
            m = re.match(r"^\S*idioms\.c:(\d+)", t)
            if m:
                line = int(m.group(1))
                continue
            m = re.match(r"^\s*([0-9a-f]+):\t(\S+)\t?(.*)$", t)
            if m and fn:
                target = re.match(r"^(.*?)([0-9a-f]+) <[^>]*>$", m.group(3))
                args = re.sub(r"\s*#.*$", "", m.group(3)) if not target else target.group(1)
                rows.append([int(m.group(1), 16), m.group(2), args.replace(",", ", ").replace("0x", "0x"), line - src[fn][0], int(target.group(2), 16) if target else None])
                continue
            m = re.match(r"^\s*[0-9a-f]+: R_RISCV_CALL_PLT\s+(\w+)", t)
            if m:
                rows[-1][1:3] = ["call", m.group(1)]                  # auipc + jalr 合起来就是 call
                rows[-1].append("skip")
    for fn, opts in views.items():
        for opt, rows in opts.items():
            kept, skip = [], False
            for r in rows:
                if skip:
                    skip = False
                    continue
                skip = len(r) > 5
                kept.append(r[:5])
            marks = {a: f"L{k + 1}" for k, a in enumerate(sorted({r[4] for r in kept if r[4] is not None}))}
            opts[opt] = [[marks.get(a, ""), f"{op:<5} {args}{marks.get(t, '')}".rstrip(), n] for a, op, args, n, t in kept]
            if not kept or any(not 0 <= r[2] < len(src[fn][1]) for r in opts[opt]):
                raise GenError(f"iss_cview：{fn} {opt} 的行号不对 {opts[opt]}")
        data.append({"name": fn, "c": src[fn][1], "views": opts})
    return data_block("iss-cview", data)


# ─────────────────────────────── 段的布局 ───────────────────────────────
@gen("iss_layout")
def layout(pg, pos, kw, cap):
    size = {m[0]: (int(m[1]), int(m[2])) for m in re.findall(r"^(\.\w+)\s+(\d+)\s+(\d+)$", run("make -s sections-demo", "labs/iss").out, re.M)}
    sym = {m[1]: int(m[0], 16) for m in re.findall(r"^([0-9a-f]{8}) \w (\w+)$", run("make -s symbols-demo", "labs/iss").out, re.M)}
    end = sum(size[".bss"])
    f = Fig(840, 444)
    f.text(180, 20, "demo.elf：文件里有什么", 14, "f-ink", weight=700)
    f.text(560, 20, "装进存储器之后", 14, "f-ink", weight=700)
    rows = [(".text", "指令", "comb", 116, [("启动代码 start.s", sym["_start"]), ("sum、print、main", sym["sum"]), ("libgcc 的除法", sym["__divsi3"])]),
            (".rodata", "只读的常数", "gold", 48, [("text", sym["text"])]), (".data", "有初值的全局变量", "mem", 48, [("table", sym["table"])]), (".bss", "没有初值的全局变量", "ctl", 48, [("total", sym["total"])])]
    y = 48
    f.box(60, y, 240, 34, "文件头：入口地址、各段在哪里", role="io", size=12.5, weight=600, rx=5)
    yy = 90
    for name, what, role, h, parts in rows:
        n, at = size[name]
        if name != ".bss":
            f.rect(60, yy, 240, h, f"f-{role}", 5, 'stroke-width="1.4"')
            f.text(180, yy + h / 2 - 9, name, 14, "f-ink", mono=True, weight=700)
            f.text(180, yy + h / 2 + 10, f"{what}，{n} 字节", 12, "f-ink2")
        else:
            f.rect(60, yy, 240, h, f"f-{role}", 5, 'stroke-width="1.3" stroke-dasharray="5 4" opacity=".75"')
            f.text(180, yy + h / 2 - 9, name, 14, "f-ink", mono=True, weight=700)
            f.text(180, yy + h / 2 + 10, f"只记长度 {n}，没有内容", 12, "f-ink2")
        f.rect(430, yy, 260, h, f"f-{role}", 5, 'stroke-width="1.4"')
        f.wire((300, yy + h / 2), "h", 424, role=role, width=1.6, dash=name == ".bss")
        f.text(422, yy + 9, f"0x{at:04x}", 11.5, "f-dim", mono=True, anchor="end")
        for k, (label, addr) in enumerate(parts):
            yk = yy + h * (k + 0.5) / len(parts)
            f.text(446, yk, label, 12.5, "f-ink", anchor="start", weight=600)
            f.text(678, yk, f"0x{addr:x}", 12, "f-ink2", mono=True, anchor="end")
            if k:
                f.line(430, yy + h * k / len(parts), 690, yy + h * k / len(parts), role=role, width=1)
        yy += h + 2
    f.rect(430, yy, 260, 62, "f-io", 5, 'stroke-width="1.1" stroke-dasharray="4 4" opacity=".7"')
    f.text(560, yy + 20, "空着", 12.5, "f-ink2")
    f.wire((560, yy + 62), "v", yy + 36, role="hot", width=2)
    f.text(576, yy + 48, "栈往低地址长", 12, "t-hot", anchor="start", weight=650)
    f.text(422, yy + 9, f"0x{end:04x}", 11.5, "f-dim", mono=True, anchor="end")
    f.text(422, yy + 62, f"0x{sym['stack_top']:x}", 11.5, "f-dim", mono=True, anchor="end")
    f.text(700, yy + 62, "◀ sp 从这里开始", 12, "t-hot", anchor="start", weight=650)
    f.text(700, yy - 22, "启动代码清零", 12, "f-ink2", anchor="start")
    for m in f.lint():
        pg.warns.append(f"iss_layout：{m}")
    if not (size[".text"][1] == 0 and end < 0x300 and sym["_start"] == 0):
        raise GenError(f"iss_layout：{size} {sym}")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident="iss_layout", src="实测 · size -A，nm")


# ─────────────────────────────── 两张数据图 ───────────────────────────────
@gen("iss_opt")
def opt(pg, pos, kw, cap):
    rows = last_json("make -s opt JSON=1")
    by = {r["opt"]: r for r in rows}
    if by["-O0"]["each"] != 14 or by["-O1"]["each"] != 4 or by["-O2"]["each"] != 4 or not by["-Os"]["size"] < by["-O2"]["size"]:
        raise GenError(f"iss_opt：{rows} 和正文的说法对不上")
    art = chart.hbar_chart([(r["opt"], r["count"]) for r in rows], title="sum 加 100 个数，一共执行多少条指令", unit=" 条", w=620)
    return chart_figure(pg, [art], cap, ["优化级别", "函数有几条指令", "加 100 个数执行", "每多加一个数"], [[code(r["opt"]), f"{r['size']} 条", f"{r['count']} 条", f"{r['each']} 条"] for r in rows],
                        ident="iss_opt", src="实测 · make opt")


@gen("iss_mix")
def mix(pg, pos, kw, cap):
    rows = last_json("make -s mix JSON=1")
    names = ["运算", "取数", "存数", "条件分支", "跳转"]
    back, fwd = [r["backward"] for r in rows], [r["forward"] for r in rows]
    if any(b[1] / b[0] < 0.88 for b in back if b[0]) or any(f[1] / f[0] > 0.1 for f in fwd if f[0]) or not all(12 < r["shares"][3] < 29 for r in rows):
        raise GenError(f"iss_mix：{rows} 和正文的说法对不上")
    art = chart.stack_hbar([(r["name"], r["shares"]) for r in rows], names, title="执行的指令里，各类占百分之几", unit="%", w=700, digits=0)

    def rate(p):
        return f"{p[1]} / {p[0]}（{100 * p[1] / p[0]:.1f}%）" if p[0] else "没有"
    return chart_figure(pg, [art], cap, ["程序", *names, "往前的分支跳了", "往回的分支跳了"], [[escape(r["name"]), *(f"{v}%" for v in r["shares"]), rate(r["forward"]), rate(r["backward"])] for r in rows],
                        ident="iss_mix", src="实测 · make mix")

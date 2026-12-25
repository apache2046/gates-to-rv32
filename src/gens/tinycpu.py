"""四条指令的处理器（tinycpu）那一章的生成器：给两个部件用的程序和编码表、逐步长大的代码、纸上那张表、和专用电路的比较。"""
import difflib
import re
import sys

import markup
from env import ROOT
from genlib import code, data_block, escape, gen, need, run, table

DIR = "labs/tinycpu"
LAB = ROOT / DIR


def isa_rows() -> list[list]:
    """isa.txt → [[名字, [操作数…], 模板], …]，用随课的汇编器自己的读法"""
    sys.path.insert(0, str(LAB))
    import tinyasm
    return [[name, args, bits] for name, (args, bits) in tinyasm.load_isa(LAB / "isa.txt").items()]


@gen("tinycpu_data")
def tinycpu_data(pg, pos, kw, cap):
    """部件 tinycpu、tinypaper 用的数据：编码表，和 prog/、bugs/ 里的程序原文"""
    progs = [("sum3", "prog/sum3.asm", "1 + 2 + 3"), ("sum", "prog/sum.asm", "1 加到 10"), ("pow2", "prog/pow2.asm", "翻倍：1 2 4 … 128"),
             ("fib", "prog/fib.asm", "Fibonacci 数列"), ("mul_loop", "prog/mul_loop.asm", "12 × 13，转圈加"),
             ("order", "bugs/sum_order.asm", "有毛病：加的次序反了"), ("noinit", "bugs/sum_noinit.asm", "有毛病：忘了赋初值"), ("nostop", "bugs/sum_nostop.asm", "有毛病：忘了停机")]
    # 编辑框窄，注释往左靠一靠
    text = {i: re.sub(r"[ \t]+#", "  #", (LAB / f).read_text(encoding="utf-8")) for i, f, _ in progs}
    return data_block("tinycpu-data", {"isa": isa_rows(), "progs": [{"id": i, "title": t, "text": text[i]} for i, _, t in progs]})


@gen("tinycpu_asm")
def tinycpu_asm(pg, pos, kw, cap):
    """@gen tinycpu_asm prog/sum3.asm → 整份程序。语法着色借用汇编的，标签写成 tinycpu 自己的"""
    path = f"{DIR}/{pos[0]}"
    pg.stats["code"] += 1
    html = markup.code_block((ROOT / path).read_text(encoding="utf-8").rstrip("\n"), "asm", path, href=f"../{path}", cap=markup.inline(cap, pg) if cap else "")
    if html.count("RISC-V 汇编") != 1:
        return pg.error("tinycpu_asm：代码框的语言标签变了，去看 tools/book/hilite.py")
    return html.replace("RISC-V 汇编", "tinycpu 汇编")


@gen("tinycpu_step")
def tinycpu_step(pg, pos, kw, cap):
    """@gen tinycpu_step 3 [from= upto=] :: 说明 → 第 3 步的代码，和上一步不同的行加底色"""
    n = int(pos[0])
    name = {5: "tinycpu.sv"}.get(n, f"steps/step{n}.sv")
    new = (LAB / name).read_text(encoding="utf-8").rstrip("\n").split("\n")
    old = (LAB / f"steps/step{n - 1}.sv").read_text(encoding="utf-8").rstrip("\n").split("\n")
    a = next(i for i, t in enumerate(new) if re.search(kw.get("from", "^module"), t))
    b = next((i for i, t in enumerate(new) if i > a and re.search(kw["upto"], t)), len(new)) if "upto" in kw else len(new)
    while not new[b - 1].strip():
        b -= 1
    changed = set()
    for op, _, _, j1, j2 in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if op in ("insert", "replace"):
            changed |= {j + 1 for j in range(j1, j2) if new[j].strip()}
    part = new[a:b]
    pad = min(len(t) - len(t.lstrip()) for t in part if t.strip())
    pg.stats["code"] += 1
    return markup.code_block("\n".join(t[pad:] for t in part), "sv", f"{DIR}/{name}", first=a + 1, numbers=True, hl={i for i in changed if a < i <= b},
                             note=f"第 {a + 1}–{b} 行，底色是这一步新写的", href=f"../{DIR}/{name}", cap=markup.inline(cap, pg) if cap else "")


@gen("tinycpu_paper")
def tinycpu_paper(pg, pos, kw, cap):
    """纸上那张表的答案，从处理器仿真留下的记录里取：compare-NAME 通过之后的 build/NAME.trace"""
    name = pos[0]
    r = run(f"make -s compare-{name}", DIR, save=[f"build/{name}.trace"])
    need(r, r"PASS\s+(\d+) 条指令，每一条都和标准答案一样", int)
    recs = [t.split() for t in r.files[f"build/{name}.trace"].read_text().split("\n") if t]
    asm = dict(re.findall(r"^\s*\d+\s+(\d+)  [01]{8}  (\S.*?)\s{2,}", run(f"make -s run-{name}", DIR).out, re.M))
    rows, last = [], ["x"] * 4
    for n, (pc, *regs, nxt, out) in enumerate(recs, 1):
        cells = [f"<strong>{v}</strong>" if v != o or asm[pc].startswith(("set", "add")) and asm[pc].split()[1].startswith(f"r{k}") else v for k, (v, o) in enumerate(zip(regs, last))]
        jump = f"<strong>{nxt}</strong>" if int(nxt) != (int(pc) + 1) % 16 else nxt
        rows.append([str(n), pc, code(asm[pc]) + (f"　送出 {out}" if out != "-" else ""), *cells, jump])
        last = regs
    return table(["第几步", "PC", "指令", "r0", "r1", "r2", "r3", "下一个 PC"], rows, "cc.ccccc")


@gen("tinycpu_fixed")
def tinycpu_fixed(pg, pos, kw, cap):
    """同一件事（1 加到 10），专用电路和处理器各要多少周期、多大、多快"""
    cyc_f = need(run("make -s sim-sum_fixed", DIR), r"(\d+) 个周期，和是 55", int)
    cyc_c = need(run("make -s run-sum", DIR), r"^\s*(\d+)\s+\d+\s+\S+\s+out r2\s+送出 55", int)
    rows, size, time = [], [], []
    for name, what, cyc in (("sum_fixed", "专用电路", cyc_f), ("tiny_top", "tinycpu 加程序 ROM", cyc_c)):
        r = run(f"make -s fmax-{name}", DIR)
        lc, mhz = need(r, r"ICESTORM_LC:\s+(\d+)/", int), need(r, r"Max frequency.*?: ([\d.]+) MHz")
        size.append(lc)
        time.append(cyc / mhz * 1000)
        rows.append([f"{what}（{code(name + '.sv')}）", str(cyc), str(lc), f"{mhz:.0f} MHz", f"{time[-1]:.0f} ns"])
    need(run("make -s clocks-sum_fixed", DIR), r"触发器 (17) 只")
    need(run("make -s clocks-tinycpu", DIR), r"触发器 (45) 只")
    # 正文写的是“面积是 6 倍多”“时间是 9 倍左右”：工具换了版本、数字变了，就回去改正文
    if not (6 <= size[1] / size[0] < 7 and 8.5 <= time[1] / time[0] < 9.8):
        return pg.error(f"tinycpu_fixed：面积比 {size[1] / size[0]:.2f}、时间比 {time[1] / time[0]:.2f}，和 #cost 一节的说法不符")
    return table(["把 1 加到 10", "周期", "iCE40 逻辑单元", "最高频率", "算完要多久"], rows, ".rrrr")

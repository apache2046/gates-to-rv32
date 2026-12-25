"""isa 一章的生成器：全部内容都来自随课的汇编器和模拟器，或者实际编译、综合的结果。"""
from __future__ import annotations

import json
import re

import chart
import markup
import rvasm
import rvsim
from env import ROOT
from figlib import Fig, tw
from genlib import GenError, chart_figure, code, data_block, escape, gen, run, table

LAB = ROOT / "labs" / "isa"
ABI = rvsim.ABI


def nb(text: str, size: str = "") -> str:
    """不折行的代码（表格里的整条指令）。"""
    return code(text).replace("<code", f'<code style="white-space:nowrap{size}"', 1)


# ─────────────────────────────── 指令解剖台的示例、伪指令表、报错表 ───────────────────────────────
@gen("isa_examples")
def examples(pg, pos, kw, cap):
    items = [("add a0, a1, a2", 0), ("sub a0, a1, a2", 0), ("addi sp, sp, -16", 0), ("srai t0, t0, 4", 0), ("lw ra, 12(sp)", 0), ("sw ra, 12(sp)", 0),
             ("bge t1, t0, 12", 20), ("jal ra, 44", 24), ("lui a2, 0xDEADC", 0), ("jalr zero, 0(ra)", 0), ("addi zero, zero, 0", 0), ("ebreak", 0)]
    return data_block("isa-examples", [[rvsim.disasm(w), w] for w in (rvasm.encode_one(t, pc) for t, pc in items)])


@gen("isa_pseudo")
def pseudo(pg, pos, kw, cap):
    """每条伪指令实际变成什么：先汇编，再反汇编。"""
    items = [("nop", "什么也不做"), ("mv a0, a1", "复制寄存器"), ("li a0, 5", "装入一个小常数"), ("li a0, 0xDEADBEEF", "装入任意的 32 位常数"),
             ("la a0, L", "装入标号的地址（相对这条指令自己）"), ("not a0, a1", "按位取反"), ("neg a0, a1", "取负"), ("seqz a0, a1", "`a1` 等于 0 则 `a0` = 1，否则 0"),
             ("snez a0, a1", "`a1` 不等于 0 则 `a0` = 1，否则 0"), ("j L", "无条件跳转"), ("jr a0", "跳到寄存器里的地址"), ("jal L", "调用函数，返回地址存进 `ra`"),
             ("ret", "从函数返回"), ("beqz a0, L", "等于 0 就跳"), ("bgt a0, a1, L", "大于就跳：交换操作数的 `blt`"), ("ble a0, a1, L", "小于等于就跳：交换操作数的 `bge`")]
    rows = []
    for text, what in items:
        words = rvasm.assemble(f"{text}\nnop\nL: ebreak\n").words[:-2]
        far = 4 * (len(words) + 1)
        real = [nb(re.sub(rf"\b0x{far:x}\b", "L", rvsim.disasm(w, 4 * i))) for i, w in enumerate(words)]
        rows.append([nb(text), "<br>".join(real), markup.inline(what, pg)])
    return table(["你写的", "汇编器实际生成的", "用途"], rows)


@gen("isa_asmerrors")
def asmerrors(pg, pos, kw, cap):
    """初学者常见的写错方式，汇编器各说什么。左边一列必须真的报错，右边一列必须真的能汇编。"""
    items = [("addi a0, a0, 5000", "li   t0, 5000\nadd  a0, a0, t0", "立即数只有 12 位"), ("subi a0, a0, 1", "addi a0, a0, -1", "没有减常数的指令：加一个负数"),
             ("add a0, a0, 1", "addi a0, a0, 1", "加常数要用带 `i` 的那条"), ("lw a1, a0", "lw   a1, 0(a0)", "地址写成“偏移(寄存器)”"),
             ("mov a2, a0", "mv   a2, a0", "复制寄存器叫 `mv`"), ("add a3, a0, A1", "add  a3, a0, a1", "寄存器名用小写"), ("beq a0, a1, lop", "beq  a0, a1, loop", "标号要写得一模一样"),
             ("li a0, loop", "la   a0, loop", "标号的地址用 `la` 装")]
    rows = []
    for wrong, right, why in items:
        try:
            rvasm.assemble(f"loop:\n{wrong}\n", filename="x.s")
            raise GenError(f"isa_asmerrors：{wrong!r} 居然能汇编")
        except rvasm.AsmError as e:
            said = e.msg
        rvasm.assemble(f"loop:\n{right}\n")
        rows.append([nb(wrong), escape(said), "<br>".join(nb(re.sub(r" +", " ", t)) for t in right.split("\n")), markup.inline(why, pg)])
    return table(["你写的", "汇编器说", "应当写成", "原因"], rows)


# ─────────────────────────────── 立即数 ───────────────────────────────
def imm_sources(kind: str) -> list[int | None]:
    """立即数的第 k 位来自机器码的第几位：每次只把机器码的一位置 1，看模拟器拼出来的立即数哪几位变了。"""
    out: list[int | None] = [None] * 32
    for b in range(7, 32):
        v = rvsim.immediate(kind, 1 << b) & 0xFFFFFFFF
        for k in range(32):
            if v >> k & 1:
                out[k] = b
    return out


def straight_sources() -> dict[str, list[int | None]]:
    """假想的编码（labs/isa/alt/immgen_straight.sv）：B、J 型的字段按次序排，用时左移一位。"""
    out = {k: imm_sources(k) for k in "ISU"}
    out["B"] = [None] + list(range(7, 12)) + list(range(25, 32)) + [31] * 19
    out["J"] = [None] + list(range(12, 32)) + [31] * 11
    return out


@gen("isa_immmap")
def immmap(pg, pos, kw, cap):
    src = {k: imm_sources(k) for k in "ISBUJ"}
    f = Fig(840, 318)
    x0, y0, cw, rh = 118, 56, 22.2, 33
    f.text(x0 + 16 * cw, 14, "立即数的第几位", 12.5, "f-ink2", weight=600)
    for k in range(32):
        f.text(x0 + (31.5 - k) * cw, 34, str(k), 11, "f-dim", mono=True)
    for r, kind in enumerate("ISBUJ"):
        y = y0 + r * rh
        f.text(x0 - 14, y + 14, f"{kind} 型", 14, "f-ink", weight=700, anchor="end")
        for k in range(32):
            s = src[kind][k]
            same = s is not None and sum(src[o][k] == s for o in "ISBUJ") > 1
            role = "io" if s is None else "gold" if s == 31 else "data" if same else "hot"
            x = x0 + (31 - k) * cw
            f.rect(x + 0.8, y, cw - 1.6, rh - 5, f"f-{role}", 3, 'stroke-width="1"' + (' opacity=".5"' if s is None else ""))
            f.text(x + cw / 2, y + 14, "0" if s is None else str(s), 11.5, "f-dim" if s is None else "f-ink", mono=True, weight=500 if s is None else 700)
    count = [[len({m[o][k] for o in "ISBUJ"} - {None}) for k in range(32)] for m in (src, straight_sources())]
    for r, (label, ns) in enumerate(zip(("几个来源", "按次序排的话"), count)):
        y = y0 + 5 * rh + 14 + r * 26
        f.text(x0 - 14, y, label, 12.5, "f-ink2", anchor="end", weight=600)
        for k, n in enumerate(ns):
            f.text(x0 + (31.5 - k) * cw, y, str(n), 12.5, "t-hot" if n > 2 else "f-ink", mono=True, weight=700)
    x = 60.0
    for role, s in (("gold", "符号位，总是第 31 位"), ("data", "和别的格式共用同一根线"), ("hot", "只有这一种格式用这根线"), ("io", "恒为 0")):
        f.rect(x, 292, 15, 15, f"f-{role}", 3, 'stroke-width="1"')
        f.text(x + 22, 300, s, 12.5, "f-ink2", anchor="start")
        x += 22 + tw(s, 12.5) + 30
    for m in f.lint():
        pg.warns.append(f"isa_immmap：{m}")
    if any(src[o][31] != 31 for o in "ISBUJ") or [k for k in range(32) if count[0][k] > 2] != [11] or count[0][11] != 3 or max(count[1]) != 4 \
            or any(count[0][k] != 1 for k in range(5, 11)):
        raise GenError("isa_immmap：来源的个数和正文的说法对不上")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident="isa_immmap", src="由 rvsim 的译码逐位试出")


@gen("isa_immcost")
def immcost(pg, pos, kw, cap):
    a, b = json.loads(run("make -s immcost JSON=1", "labs/isa").out.split("\n")[-1])
    if not (1.6 < b["lut"] / a["lut"] < 2.4 and 1.4 < b["fanout"] / a["fanout"] < 2.2 and 1.2 < b["transistors"] / a["transistors"] < 1.7):
        raise GenError(f"isa_immcost：{a} {b} 和正文的说法对不上")
    rows = [[t, str(a[k]), str(b[k]), f"{b[k] / a[k]:.1f} 倍"] for t, k in
            (("iCE40 FPGA 上的 4 输入查找表", "lut"), ("做成 CMOS 门要用的晶体管", "transistors"), ("指令的各位一共接到多少个门输入上", "fanout"))]
    return table(["", "RISC-V 的排法<br><code>immgen.sv</code>", "按次序排<br><code>alt/immgen_straight.sv</code>", "差几倍"], rows, align=".rrr")


# ─────────────────────────────── 走一遍栈 ───────────────────────────────
WALKS = [("call", "call.s", "两层调用", 100), ("fact", "fact.s", "递归：fact(3)", 100), ("nora", "bugs/call_nora.s", "忘了存 ra", 13), ("nos0", "bugs/fact_nos0.s", "忘了存 s0", 100)]
SHOW = ["sp", "ra", "a0", "a1", "s0", "t0"]
# (程序, 这一行代码, 第几次执行到)：在解释后面补一句，点出这一步要看什么
POINT = {
    ("fact", "sw    s0, 8(sp)", 0): "它是调用者的东西，借用 s0 之前先替它收好。",
    ("fact", "mv    a1, s0", 0): "fact(1) 也用过 s0，但它还原了，所以 n 还是 2。",
    ("fact", "mv    a1, s0", 1): "隔了两层调用，这一层的 n 还在。",
    ("nora", "jal   twice", 0): "ra 里原来那个回 main 的地址，就在这一步被盖掉了。",
    ("nos0", "mv    s0, a0", 1): "上一层放在 s0 里的 3 被盖掉了，没有人替它存过。",
    ("nos0", "mv    a1, s0", 0): "这里本该是 2：fact(1) 把 s0 改成了 1，又没有还原。",
    ("nos0", "mv    a1, s0", 1): "这里本该是 3。",
    ("nos0", "ebreak", 0): "正确的答案是 6。",
}


def walk(name: str, path: str, limit: int) -> dict:
    """在模拟器上单步走完一个程序，记下每一步：执行的是哪一行、改了什么、一句解释。"""
    text = (LAB / path).read_text(encoding="utf-8")
    asm = rvasm.Assembler(0, False, path)
    asm.scan(text)
    asm.layout()
    img = asm.emit()
    lines = text.split("\n")
    line_of, src, index = {}, [], {}
    for st in asm.stmts["text"]:
        addr = asm.start["text"] + st.offset
        for size in st.sizes:
            line_of[addr] = st.line
            addr += size
    for n in range(1, len(lines) + 1):
        body = rvasm.strip_comment(lines[n - 1]).rstrip()
        addr = next((a for a, m in line_of.items() if m == n), None)
        if addr is not None:
            index[n] = len(src)
            m = re.match(r"^(\w+:)?\s*(\S+)\s*(.*)$", body.strip())
            src.append([addr, m.group(1) or "", (m.group(2).ljust(5) + " " + re.sub(r"\s+", " ", m.group(3))).rstrip()])
    names = {a: n for n, a in img.symbols.items()}
    funcs = {"quad", "twice", "fact", "mul", "main"}

    def where(addr: int) -> str:
        f = max((a for a in names if a <= addr and names[a] in funcs), default=0)
        return names.get(f, "main")

    sim = rvsim.Sim()
    sim.load_words(img.words)
    steps, chain, low, times = [], ["main"], 0x1000, {}
    while not sim.halted and len(steps) < limit:
        before, pc = list(sim.x), sim.pc
        r = sim.step()
        i = rvsim.decode(r.insn)
        regs = {ABI[r.rd]: r.rd_val} if r.rd and ABI[r.rd] in SHOW else {}
        mem, event = 0, 0
        h = lambda v: f"0x{v:04x}" if v < 0x10000 else f"0x{v:08x}"                    # noqa: E731
        if i.name == "jal" and i.rd == 1 or i.name == "jalr" and i.rd == 1:
            callee = f"{names[r.next_pc]}({', '.join(str(rvsim.s32(before[10 + k])) for k in range(2 if names[r.next_pc] == 'mul' else 1))})"
            chain.append(callee)
            event = ["call", callee]
            say = f"调用 {callee}：把下一条指令的地址 {h(r.rd_val)} 记进 ra，然后跳到 {h(r.next_pc)}。"
        elif i.name == "jalr" and i.rd == 0 and i.rs1 == 1:
            if r.next_pc == pc:
                say = f"ra 里是 {h(pc)}，正是这条 ret 自己的地址：跳过去还是它，再也出不去了。"
            else:
                gone = chain.pop()
                event = ["ret", chain[-1]]
                say = f"{gone} 做完了，跳到 ra 里的地址 {h(r.next_pc)}，回到 {chain[-1]}。"
        elif i.name == "jal":
            say = f"跳到 {h(r.next_pc)}。"
        elif i.name in rvsim.BRANCHES:
            say = "条件成立，" + f"跳到 {h(r.next_pc)}。" if r.next_pc != pc + 4 else "条件不成立，接着往下走。"
        elif i.name == "addi" and i.rd == 2:
            a, b = before[2], r.rd_val
            say = (f"sp 减 {a - b}：在栈上借 {a - b} 个字节（{h(b)} – {h(a - 1)}），归 {chain[-1]} 用。" if b < a else
                   f"sp 加 {b - a}：把借的 {b - a} 个字节还回去。里面的内容没有擦掉，只是不再归谁。")
        elif i.name == "sw":
            mem = [r.mem_addr, r.mem_wdata, ABI[i.rs2]]
            low = min(low, r.mem_addr)
            say = f"把 {ABI[i.rs2]} 的值 {h(r.mem_wdata)} 存到栈上，地址 {h(r.mem_addr)}。"
        elif i.name == "lw":
            say = f"从地址 {h(r.mem_addr)} 取回 {ABI[r.rd]}：{h(r.rd_val)}。"
        elif i.name == "ebreak":
            say = f"停机。a0 = {rvsim.s32(sim.x[10])}。"
        elif i.name == "lui" and i.rd == 2:
            say = f"sp 指向栈顶 {h(r.rd_val)}。栈从这里往低地址长。"
        else:
            say = f"{ABI[r.rd]} = {rvsim.s32(r.rd_val)}。"
        what = src[index[line_of[pc]]][2]
        times[what] = times.get(what, -1) + 1
        say += POINT.get((name, what, times[what]), "")
        steps.append([index[line_of[pc]], say, regs, mem, event])
        low = min(low, sim.x[2] if sim.x[2] else 0x1000)
    end = steps[-1][1] if not sim.halted else ""
    return {"id": name, "src": src, "steps": steps, "low": low, "stuck": bool(end), "next": index.get(line_of.get(sim.pc), -1)}


@gen("isa_stackwalk")
def stackwalk(pg, pos, kw, cap):
    data = []
    for name, path, title, limit in WALKS:
        w = walk(name, path, limit)
        data.append({**w, "title": title, "file": path.split("/")[-1]})
    by = {d["id"]: d for d in data}
    # 正文说到的几件事，在这里核对
    if len(by["call"]["steps"]) != 15 or len(by["fact"]["steps"]) != 70 or by["fact"]["low"] != 0xFD0 or not by["nora"]["stuck"]:
        raise GenError(f"isa_stackwalk：{[(d['id'], len(d['steps']), hex(d['low']), d['stuck']) for d in data]}")
    return data_block("isa-stackwalk", data)


@gen("isa_factstack")
def factstack(pg, pos, kw, cap):
    """fact(3) 的栈在五个时刻的样子：从真实的执行记录里取出来画。"""
    w = walk("fact", "fact.s", 100)
    mem, sp, frames, chain, snaps = {}, 0x1000, [], ["main"], []
    marks = []
    for line, say, regs, m, ev in w["steps"]:
        if ev:
            chain.append(ev[1]) if ev[0] == "call" else chain.pop()
        if "sp" in regs and sp != regs["sp"]:
            if regs["sp"] < sp:
                frames.append((chain[-1], sp, regs["sp"]))
            else:
                frames.pop()
            sp = regs["sp"]
        if m:
            mem[m[0]] = (m[1], m[2], chain[-1])
        snaps.append((list(chain), dict(mem), sp, list(frames), regs))
    # 五个时刻：每一层的 s0 刚存好；fact(1) 刚还掉栈；fact(2) 刚还掉栈
    depth = [k for k, s in enumerate(snaps) if w["steps"][k][3] and w["steps"][k][3][2] == "s0"]
    pops = [k for k, s in enumerate(snaps) if "sp" in s[4] and k > depth[-1]]
    marks = [(depth[0], "① 进入 fact(3)"), (depth[1], "② 进入 fact(2)"), (depth[2], "③ 进入 fact(1)"), (pops[0], "④ fact(1) 还栈"), (pops[1], "⑤ fact(2) 还栈")]
    f = Fig(840, 420)
    roles = {"fact(3)": "data", "fact(2)": "seq", "fact(1)": "ctl"}
    colw, x0, rh, y0 = 154, 66, 24, 66
    for n in range(12):
        f.text(x0 - 8, y0 + n * rh + rh / 2, f"0x{0xFFC - 4 * n:03x}", 11, "f-dim", anchor="end", mono=True)
    for c, (k, title) in enumerate(marks):
        chain, mem, sp, frames, _ = snaps[k]
        x = x0 + c * colw
        f.text(x + 59, 20, title, 13, "f-ink", weight=700)
        f.text(x + 59, 42, "sp = " + f"0x{sp:04x}", 11.5, "t-hot", mono=True, weight=700)
        for n in range(12):
            a = 0xFFC - 4 * n
            owner = next((o for o, hi, lo in frames if lo <= a < hi), None)
            y = y0 + n * rh
            f.rect(x, y, 118, rh - 2, f"f-{roles[owner]}" if owner else "f-io", 3, 'stroke-width="1.1"' + ("" if owner else ' stroke-dasharray="3 3" opacity=".6"'))
            if a in mem:
                v, name, _o = mem[a]
                f.text(x + 59, y + rh / 2 - 1, f"{name} = {v:x}" if name == "s0" else f"{name} = 0x{v:02x}", 12, "f-ink" if owner else "f-dim", mono=True, weight=700 if owner else 500)
        ys = y0 + (0x1000 - sp) // 4 * rh - 1
        f.wire((x + 146, ys), "h", x + 121, role="hot", width=2)
    y = y0 + 12 * rh + 26
    for i, (o, role) in enumerate(roles.items()):
        f.rect(170 + i * 190, y - 8, 16, 16, f"f-{role}", 4, 'stroke-width="1.2"')
        f.text(194 + i * 190, y, f"归 {o} 的 16 个字节", 12.5, "f-ink2", anchor="start")
    f.text(420, y + 28, "每一层都有自己的 ra 和自己的 s0，互不相干。红箭头是 sp：它下面的格子不归任何人", 13, "f-ink2")
    for m in f.lint():
        pg.warns.append(f"isa_factstack：{m}")
    vals = [mem[a][0] for a in (0xFF8, 0xFE8, 0xFD8)]
    if vals != [0, 3, 2] or [snaps[k][1][a][0] for k, a in ((depth[0], 0xFFC), (depth[1], 0xFEC), (depth[2], 0xFDC))] != [0x0C, 0x30, 0x30]:
        raise GenError(f"isa_factstack：栈里的值 {vals} 和正文的说法对不上")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident="isa_factstack", src="实测 · rvsim 运行 fact.s")


# ─────────────────────────────── 和别的指令集比 ───────────────────────────────
@gen("isa_style")
def style(pg, pos, kw, cap):
    rows = {r["name"]: r for r in json.loads(run("make -s density STYLE=1 JSON=1", "labs/isa").out.split("\n")[-1])}
    want = ["RV32I", "ARM AArch64", "ARM Thumb-2", "x86-64"]
    if any(n not in rows for n in want) or [rows[n]["count"] for n in want] != [5, 3, 3, 3]:
        raise GenError(f"isa_style：{rows}")
    cells = ["<br>".join(nb(t, ";font-size:11.5px") for t in rows[n]["insns"]) for n in want]
    return table([f"{n}（{rows[n]['bytes']} 字节）" for n in want], [cells])


@gen("isa_density")
def density(pg, pos, kw, cap):
    rows = json.loads(run("make -s density JSON=1", "labs/isa").out.split("\n")[-1])
    by = {r["name"]: r for r in rows}
    if len(rows) != 5 or not (by["RV32IC"]["bytes"] < 0.7 * by["RV32I"]["bytes"] and by["RV32IC"]["bytes"] < by["x86-64"]["bytes"] < by["RV32I"]["bytes"]
                              and abs(by["RV32I"]["bytes"] - by["ARM AArch64"]["bytes"]) < 25 and abs(by["RV32IC"]["bytes"] - by["ARM Thumb-2"]["bytes"]) < 25):
        raise GenError(f"isa_density：{rows} 和正文的说法对不上")
    art = chart.hbar_chart([(r["name"], r["bytes"]) for r in rows], title="六个小函数编译出来一共多少字节", unit=" 字节", w=620)
    return chart_figure(pg, [art], cap, ["指令集", "字节", "指令条数", "平均每条"], [[r["name"], str(r["bytes"]), str(r["count"]), f"{r['bytes'] / r['count']:.1f} 字节"] for r in rows],
                        ident="isa_density", src="实测 · make density")

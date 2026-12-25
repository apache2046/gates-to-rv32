"""《单周期处理器》（single）的数据图和部件数据：37 条指令的控制信号表、每条指令走过的路、面积、最慢的一条路。"""
import importlib.util
import json
import sys

import chart
import markup
from figlib import Fig
from genlib import chart_figure, code, data_block, gen, run, table

LAB = "cpu/single"
sys.path.insert(0, str(markup.ROOT / "tools"))
import rvsim  # noqa: E402


def load(rel: str):
    """按路径载入实验目录里的一个 Python 文件（名字太普通，不放进搜索路径）。"""
    spec = importlib.util.spec_from_file_location("lab_" + rel.replace("/", "_").replace(".", "_"), markup.ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ctrltab = load("cpu/tb/ctrltab.py")
pathlab = load("cpu/single/path/path.py")


# ─────────────────────────── 37 条指令 × 控制信号 ───────────────────────────
@gen("single_ctrltab")
def ctrl_table(pg, pos, kw, cap):
    """make decode-all37：译码器仿真打印出来的，不是手抄的。"""
    res = run("make -s decode-all37", LAB, save=["build/all37.dec"])
    rows = ctrltab.parse(res.files["build/all37.dec"].read_text())
    if len(rows) != 37 or any(r["illegal"] or r["halt"] for r in rows):
        return pg.error(f"single_ctrltab：应当是 37 条合法指令，得到 {len(rows)} 条\n{res.out[-400:]}")
    out = []
    for r in rows:
        op = ctrltab.ALU_OP[r["alu_op"]]
        dim = lambda s: f'<span style="color:var(--ink3)">{s}</span>'          # noqa: E731 - 和默认值相同的写淡一点
        a, b, wb = ctrltab.A_SEL[r["a_sel"]], ctrltab.B_SEL[r["b_sel"]], ctrltab.WB_SEL[r["wb_sel"]]
        out.append([code(r["asm"].split()[0]), code(r["asm"]),
                    "<b>1</b>" if r["reg_we"] else dim("0"), dim(a) if a == "rs1" else f"<b>{a}</b>", dim(b) if b == "imm" else f"<b>{b}</b>",
                    dim(op) if op == "add" else f"<b>{op}</b>", dim("–") if not r["reg_we"] else dim(wb) if wb == "alu" else f"<b>{wb}</b>",
                    "<b>读</b>" if r["mem_re"] else "<b>写</b>" if r["mem_we"] else dim("–"),
                    "<b>jalr</b>" if r["jalr"] else "<b>jump</b>" if r["jump"] else "<b>branch</b>" if r["branch"] else dim("–")])
    head = ["指令", "例子", "reg_we", "a_sel", "b_sel", "alu_op", "wb_sel", "存储器", "改 PC"]
    return table(head, out, align="..ccccccc") + '<p class="runcap">来自 <code>make decode-all37</code>：把 37 条指令一条条喂给译码器，记下它的输出。和默认值相同的写成浅色。</p>'


# ─────────────────────────── 一条指令走过哪些路 ───────────────────────────
SIGN = {"add": "+", "sub": "−"}


def num(v: int, hexa: bool = False) -> str:
    s = v - (1 << 32) if v >> 31 else v
    return str(s) if not hexa and -10000 < s < 4096 else f"0x{v:x}"


def journey(r: dict) -> dict:
    """由一个周期里真实的信号值，写出点亮哪些线、每一段发生了什么。"""
    u = r["used"]
    name = r["asm"].split()[0]
    a_sel, b_sel, wb_sel = ctrltab.A_SEL[r["a_sel"]], ctrltab.B_SEL[r["b_sel"]], ctrltab.WB_SEL[r["wb_sel"]]
    op = ctrltab.ALU_OP[r["alu_op"]]
    rs1, rs2 = rvsim.ABI[r["insn"] >> 15 & 31], rvsim.ABI[r["insn"] >> 20 & 31]
    rd = rvsim.ABI[r["insn"] >> 7 & 31]
    mem, br, taken = bool(r["mem_re"] or r["mem_we"]), bool(r["branch"]), bool(r["take"])
    addr = mem or br or bool(r["jump"]) or name == "auipc" or rs1 == "ra"      # 这些指令里 ALU 算的是地址，写成十六进制

    on = {"pc": True, "pc_4": u["pc_plus4"], "insn": True, "insn_d": True, "insn_i": u["imm"], "imm": u["imm"],
          "f_rs1": u["rs1_data"], "rs1": u["rs1_data"], "rs1_a": u["alu_a"] and a_sel == "rs1", "rs1_c": br,
          "f_rs2": u["rs2_data"], "rs2": u["rs2_data"], "rs2_b": u["alu_b"] and b_sel == "rs2", "rs2_c": br, "rs2_d": bool(r["mem_we"]),
          "pc_a": u["alu_a"] and a_sel == "pc", "alu_a": u["alu_a"], "alu_b": u["alu_b"], "alu_m": mem, "alu_p": taken,
          "alu_w": u["wb_data"] and wb_sel == "alu", "dmem_wb": u["load_data"], "pc4_w": u["wb_data"] and wb_sel == "pc+4",
          "pc4_p": not taken, "pcnext": True, "wb": u["wb_data"], "f_rd": u["wb_data"], "take": br or bool(r["jump"])}
    # 图上点亮的线，必须和“一根一根改掉去试”的结果说同一件事
    for net, wires in {"rs1_data": ("rs1_a", "rs1_c"), "rs2_data": ("rs2_b", "rs2_c", "rs2_d"), "alu_y": ("alu_m", "alu_w", "alu_p"),
                       "wb_data": ("alu_w", "dmem_wb", "pc4_w"), "pc_plus4": ("pc4_p", "pc4_w"), "alu_a": ("rs1_a", "pc_a")}.items():
        lit = any(on[w] for w in wires) or (net == "alu_a" and a_sel == "0" and u["alu_a"])
        if lit != u[net]:
            raise RuntimeError(f"{r['asm']}：图上 {net} 是 {lit}，仿真里试出来是 {u[net]}")
    alu_on = u["alu_y"]
    blocks = {"pc": True, "imem": True, "dec": True, "add4": u["pc_plus4"], "pcmux": True, "regs": u["rs1_data"] or u["rs2_data"] or u["wb_data"],
              "imm": u["imm"], "amux": u["alu_a"], "bmux": u["alu_b"], "alu": alu_on, "cmp": br, "dmem": mem, "wbmux": u["wb_data"]}

    a, b, y = num(r["alu_a"], addr), num(r["alu_b"], addr and abs(rvsim.s32(r["alu_b"])) > 2047), num(r["alu_y"], addr)
    expr = f"{a} {SIGN.get(op, op)} {b} = {y}"
    dec = [f"{n} = {num(r[k], n in ('ra', 's0', 'sp', 't0'))}" for n, k, use in ((rs1, "rs1_data", u["rs1_data"]), (rs2, "rs2_data", u["rs2_data"])) if use]
    read = f"读出 {'、'.join(dict.fromkeys(dec))}。" if dec else "两个读口照样在读，读出来的数没有人要。"
    imm = f"立即数是 {num(r['imm'], abs(rvsim.s32(r['imm'])) > 2047)}。" if u["imm"] else ""
    ex = {"lui": f"a 输入选 0：{expr}，立即数原样送了出去。", "auipc": f"a 输入选 PC：{expr}。",
          "jal": f"算跳转目标：{expr}。", "jalr": f"算跳转目标：{expr}。"}.get(name, f"ALU 算 {expr}。")
    if mem:
        ex = f"ALU 算地址：{expr}。"
    if br:
        x, z = num(r["rs1_data"]), num(r["rs2_data"], name.endswith("u") and r["rs2_data"] >> 31 == 1)
        ex = (f"比较器：{x} < {z}{'（当作无符号数）' if name.endswith('u') else ''}，{'成立，take = 1。' if taken else '不成立，take = 0。'}"
              + (f"ALU 同时算出目标：{expr}。" if taken else f"ALU 同时算出了目标 {y}，这一次没有人用。"))
    ms = "不访问。数据存储器照样按 ALU 的结果“读”着什么，没有人要。"
    if r["mem_re"]:
        ms = f"从 {num(r['alu_y'] & ~3, True)} 读出整个字 {r['rdata']:08x}" + ("。" if name == "lw" else f"，lsu 取出第 {r['alu_y'] & 3} 字节，补符号位，得到 {r['load_data']:08x}。")
    if r["mem_we"]:
        ms = f"往 {num(r['alu_y'] & ~3, True)} 写 {r['wdata']:08x}，wstrb = {r['wstrb']:04b}" + ("，4 个字节全写。" if r["wstrb"] == 15 else f"：只写第 {r['alu_y'] & 3} 字节，其余三个不动。")
    wbv = num(r["wb_data"], rd in ("ra", "s0", "sp", "t0"))
    back = f"时钟沿到来：{rd} ← {wbv}" if u["wb_data"] else "时钟沿到来：不写寄存器" if not r["reg_we"] else "写回的目的是 x0，等于丢掉"
    back += f"，PC ← {num(r['next'], True)}" + ("（跳）" if taken else "") + "。"
    vals = {"pc": num(r["pc"], True), "next": f"下一个 {num(r['next'], True)}",
            "rs1": f"{rs1}={num(r['rs1_data'], rs1 in ('ra', 's0', 't0'))}" if u["rs1_data"] else "",
            "rs2": f"{rs2}={num(r['rs2_data'])}" if u["rs2_data"] else "", "imm": f"{num(r['imm'], abs(rvsim.s32(r['imm'])) > 2047)}" if u["imm"] else "",
            "aluop": {"add": "加", "sub": "减"}.get(op, op) if alu_on else "", "aluy": y if alu_on else "",
            "mem": f"读 {r['rdata']:08x}" if r["mem_re"] else f"写 {r['wdata']:08x}" if r["mem_we"] else "",
            "wb": f"{rd} ← {wbv}" if u["wb_data"] else "", "take": f"take = {int(taken)}" if br or r["jump"] else ""}
    ctl = [["reg_we", str(r["reg_we"])], ["a_sel", a_sel], ["b_sel", b_sel], ["alu_op", op]]
    if r["reg_we"]:
        ctl.append(["wb_sel", wb_sel])
    ctl += [[k, "1"] for k in ("mem_re", "mem_we", "branch", "jump", "jalr") if r[k]]
    return {"asm": r["asm"], "word": f"{r['insn']:08x}", "wires": [k for k, v in on.items() if v], "blocks": [k for k, v in blocks.items() if v],
            "vals": vals, "ctl": ctl,
            "steps": [["① 取指", f"PC = {num(r['pc'], True)}，指令存储器给出 {r['insn']:08x}，也就是 {r['asm']}。"],
                      ["② 译码、读寄存器", read + imm], ["③ 执行", ex], ["④ 访存", ms], ["⑤ 写回", back]]}


PICK = [("lui", "lui"), ("addi", "addi"), ("add", "add"), ("sub", "sub"), ("sw", "sw"), ("sb", "sb"), ("lw", "lw"), ("lb", "lb"),
        ("blt", "blt（不跳）"), ("bltu", "bltu（跳）"), ("auipc", "auipc"), ("jal", "jal"), ("jalr", "jalr")]


@gen("single_path")
def single_path(pg, pos, kw, cap):
    """部件 dptrace 的数据：path/path.s 里每一类指令真实运行的那个周期。"""
    res = run("make -s path", LAB, save=["build/path.out"])
    rows = pathlab.parse(res.files["build/path.out"].read_text())
    first: dict = {}
    for r in rows:
        if not r["halt"]:
            first.setdefault(r["asm"].split()[0], r)
    missing = [n for n, _ in PICK if n not in first]
    if missing:
        return pg.error(f"single_path：运行里没有 {missing}")
    data = [{"label": lab, **journey(first[n])} for n, lab in PICK]
    return data_block("single-path", data) + f'<template id="single-path-svg">{pg.book.figs["single_live"]().svg()}</template>'


# ─────────────────────────── 面积 ───────────────────────────
@gen("single_area")
def single_area(pg, pos, kw, cap):
    rows = json.loads(run("make -s area JSON=1", LAB).out.splitlines()[-1])
    zh = {"regfile": "寄存器堆 regfile", "alu": "ALU", "core_single": "其余（PC、选择器、比较器）", "lsu": "访存对齐 lsu", "decoder": "译码器 decoder"}
    total = sum(r["transistors"] for r in rows)
    share = {r["module"]: r["transistors"] / total for r in rows}
    # 正文说：寄存器堆占八成，ALU 一成，译码器百分之一出头
    if not (0.78 < share["regfile"] < 0.83 and 0.09 < share["alu"] < 0.12 and 0.010 < share["decoder"] < 0.015):
        return pg.error(f"single_area：{share} 和正文的说法对不上")
    c = chart.hbar_chart([(zh[r["module"]], r["transistors"]) for r in rows], title="core_single 各部分的晶体管数（估计，不算连线）", unit=" 个", w=660)
    return chart_figure(pg, [c], cap, ["部分", "晶体管", "占比", "其中的触发器"],
                        [[zh[r["module"]], f"{r['transistors']:,}", f"{100 * share[r['module']]:.1f}%", str(r["ff"] or "–")] for r in rows]
                        + [["合计", f"{total:,}", "100%", str(sum(r["ff"] for r in rows))]], ident="single_area")


# ─────────────────────────── 一个周期里的时间花在哪 ───────────────────────────
@gen("single_cycle")
def single_cycle(pg, pos, kw, cap):
    """按布局布线工具报告的最慢一条路画，长度和纳秒成正比。"""
    r = json.loads(run("make -s critpath JSON=1", LAB).out.splitlines()[-1])
    f = Fig(840, 214)
    x0, x1 = 30, 810
    k = (x1 - x0) / r["total"]
    f.line(x0, 46, x0, 172, role="seq", width=1.6, dash=True)
    f.line(x1, 46, x1, 172, role="seq", width=1.6, dash=True)
    f.text(x0, 30, "时钟沿：PC 换成新的值", 12, "t-seq", weight=650, anchor="start")
    f.text(x1, 30, "时钟沿：写寄存器，PC 再换", 12, "t-seq", weight=650, anchor="end")
    x = x0
    short = ["取指", "读寄存器，ALU 算出地址", "读数据存储器", "对齐，选写回的数"]
    for p, role, lab in zip(r["parts"], ("mem", "comb", "mem", "ctl"), short):
        w = p["ns"] * k
        f.box(x + 1.5, 66, w - 3, 52, "", role=role, rx=6)
        f.text(x + w / 2, 83, lab, 12.5, weight=650)
        f.text(x + w / 2, 102, f"{p['ns']:.2f} ns", 12, "f-ink2", mono=False)
        x += w
    logic = r["total"] - r["wire"]
    f.box(x0 + 1.5, 134, r["wire"] * k - 3, 26, "", role="io", rx=6)
    f.text(x0 + r["wire"] * k / 2, 147, f"其中花在连线上的合计 {r['wire']:.2f} ns", 12, "f-ink2")
    f.box(x0 + r["wire"] * k + 1.5, 134, logic * k - 3, 26, "", role="gold", rx=6)
    f.text(x0 + (r["wire"] + logic / 2) * k, 147, f"查找表等元件 {logic:.2f} ns", 12, "f-ink2")
    f.text((x0 + x1) / 2, 196, f"合计 {r['total']:.2f} ns，所以时钟最快只能到 1000 ÷ {r['total']:.2f} = {1000 / r['total']:.1f} MHz", 13, weight=650)
    for w in f.lint():
        pg.warns.append(f"图 single_cycle：{w}")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident="single_cycle", src="nextpnr 的时序报告")


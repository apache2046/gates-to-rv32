"""《多周期处理器》（multi）的数据图和部件数据：微操作表、每个周期走过的路、和单周期的比较、存储器快慢的影响。"""
from __future__ import annotations

import json

import chart
import markup
import rvsim
from figlib import Fig
import runner
from genlib import chart_figure, code, data_block, gen, need, run, table
from gens.single import load, num

LAB, SINGLE = "cpu/multi", "cpu/single"
pathlab = load("cpu/multi/path/path.py")


def cycles() -> list[dict]:
    """path.s 里每条指令经过的各个周期（真实运行）。"""
    res = run("make -s path", LAB, save=["build/path.out"])
    return pathlab.parse(res.files["build/path.out"].read_text())


# ─────────────────────────── 26 ns 里谁在忙 ───────────────────────────
@gen("multi_waste")
def waste(pg, pos, kw, cap):
    """单周期处理器最慢的一条路，每一段只有一个零件在做事。长度取自 make critpath。"""
    r = json.loads(run("make -s critpath JSON=1", SINGLE).out.splitlines()[-1])
    names, roles = ["指令存储器", "寄存器堆和 ALU", "数据存储器", "对齐，写回"], ["mem", "comb", "mem", "seq"]
    f = Fig(840, 218)
    x0, x1, y0 = 150, 806, 40
    k = (x1 - x0) / r["total"]
    f.line(x0, 22, x0, 196, role="seq", width=1.8, dash=True)
    f.line(x1, 22, x1, 196, role="seq", width=1.8, dash=True)
    x = x0
    for j, (p, name, role) in enumerate(zip(r["parts"], names, roles)):
        y, w = y0 + j * 38, p["ns"] * k
        f.text(x0 - 12, y + 13, name, 12.5, "f-ink", anchor="end", weight=600)
        f.rect(x0 + 1, y, x1 - x0 - 2, 26, "f-io", 5, 'stroke-width="1" opacity=".4"')
        f.rect(x + 1, y, w - 2, 26, f"f-{role}", 5, 'stroke-width="1.6"')
        f.text(x + w / 2, y + 13, f"{p['ns']:.1f} ns", 12, "f-ink", weight=650)
        x += w
    f.text(x0, 208, "时钟沿", 11.5, "t-seq", weight=600)
    f.text(x1, 208, "时钟沿", 11.5, "t-seq", weight=600)
    f.text((x0 + x1) / 2, 208, f"合计 {r['total']:.1f} ns。灰色：结果早已给出，还得撑着不动，或者还没轮到", 12, "f-ink2")
    for w in f.lint():
        pg.warns.append(f"图 multi_waste：{w}")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident="multi_waste", src="nextpnr 的时序报告")


# ─────────────────────────── 微操作表 ───────────────────────────
KIND = [("add", "运算"), ("lw", "取数"), ("sw", "存数"), ("bltu", "条件分支"), ("jal", "`jal`"), ("jalr", "`jalr`"), ("auipc", "`auipc`")]
SYM = {"+": "+", "-": "−", "< 有符号": "<", "< 无符号": "<"}


def job(i: dict, r: dict) -> str:
    """这个周期 ALU 算什么，写成 pc + 4 这样的式子。名字是按规则猜的，猜得对不对用真实的数核对。"""
    if not r["used"]["alu_y"]:
        return ""
    name = i["asm"].split()[0]
    a = "pc" if r["state"] in ("DECODE", "BRANCH") or name in ("jal", "auipc") else "0" if name == "lui" else "a"
    b = ("4" if r["alu_b"] == 4 else "imm") if r["state"] in ("DECODE", "BRANCH") else "4" if name == "auipc" else \
        "rs2" if name in ("add", "sub") or name.startswith("b") else "imm"
    want = {"pc": r["pc"], "a": r["a"], "0": 0, "4": 4, "rs2": r["rs"], "imm": r["imm"]}
    if (want[a], want[b]) != (r["alu_a"], r["alu_b"]):
        raise RuntimeError(f"{i['asm']} 的 {r['state']}：以为是 {a}、{b}，仿真里是 {r['alu_a']:x}、{r['alu_b']:x}")
    op = pathlab.OPS[r["alu_op"]]
    return f"{a} {SYM.get(op, op)} {b}"


@gen("multi_optable")
def optable(pg, pos, kw, cap):
    items = {}
    for i in cycles():
        items.setdefault(i["asm"].split()[0], i)
    rows = []
    for name, label in KIND:
        i = items[name]
        cells = []
        for r in i["cycles"]:
            what = job(i, r)
            ops = "<br>".join(s.replace("mem[pc]", "指令").replace("mem[a]", "存储器") for _, s in pathlab.ops(r))
            line = f'<span style="color:var(--comb)">{what}</span><br>' if what else '<span style="color:var(--ink3)">ALU 闲着</span><br>' if r["state"] in ("DECODE", "EXEC", "BRANCH") else ""
            cells.append(line + f"<b>{ops}</b>" if ops else line)
        last = i["cycles"][3]["state"] if len(i["cycles"]) == 4 else ""
        if last:
            cells[3] = f'<small style="color:var(--ink3)">{last}</small><br>' + cells[3]
        cells += ["—"] * (4 - len(cells))
        rows.append([code(label.strip("`")) if label.startswith("`") else label, *cells, str(len(i["cycles"]))])
    if [r[-1] for r in rows] != ["3", "4", "4", "4", "3", "3", "3"]:
        return pg.error(f"multi_optable：周期数变了：{[r[-1] for r in rows]}")
    html = table(["指令", "FETCH", "DECODE", "EXEC", "MEM 或 BRANCH", "周期"], rows, align=".....c")
    return html + ('<p class="runcap">每一格上面是 ALU 在算什么，下面是这个周期结束时谁更新。来自 <code>make path</code>：处理器真的执行每一类指令，'
                   '每个周期停下来看。</p>')


# ─────────────────────────── 部件：一个周期一个周期地走 ───────────────────────────
PICK = [("add", "add"), ("addi", "addi"), ("lw", "lw"), ("lb", "lb"), ("sw", "sw"), ("sb", "sb"), ("blt", "blt（不跳）"), ("bltu", "bltu（跳）"),
        ("jal", "jal"), ("jalr", "jalr"), ("lui", "lui"), ("auipc", "auipc")]


def step(i: dict, n: int) -> dict:
    """第 n 个周期：点亮哪些线、哪些部件，各处是什么数，发生了什么。"""
    r, cyc = i["cycles"][n], i["cycles"]
    st, u, name = r["state"], r["used"], i["asm"].split()[0]
    insn = i["insn"]
    rs1, rs2, rd = (rvsim.ABI[insn >> s & 31] for s in (15, 20, 7))
    reads1 = bool(cyc[1]["w_a"])                                         # DECODE 里把 rs1 收进 a，就是真的要读它
    reads2 = any(c["used"]["rs"] for c in cyc[2:])                       # EXEC 或 MEM 里用到了 rs，就是 rs2
    addr = name in ("lw", "lb", "sw", "sb", "jal", "jalr", "auipc", "lui") or st in ("DECODE", "BRANCH")
    on, blocks = set(), {"fsm"}

    def light(wires: str, parts: str = "") -> None:
        on.update(wires.split())
        blocks.update(parts.split())
    if st == "FETCH":
        light("pc_m addr valid ready m_ir", "pc amx mem ir")
        if reads1:
            light("m_rs1 raddr", "rmx regs")
    else:
        light("ir_t", "ir")
    if st == "DECODE":
        light("ir_dec kind", "dec")
        if r["w_a"]:
            light("rs_t rs_a a_in", "regs xmx a")
        if reads2:
            light("ir_rs2 raddr", "rmx regs")
    if st == "EXEC" and r["w_a"]:
        light("y_a a_in", "xmx a")
    if st == "MEM":
        light("a_t a_m addr valid ready", "a amx mem")
        light(*(("rs_t rs_m", "regs") if r["wstrb"] else ("m_wb", "wmx")))
    if u["alu_y"]:
        what = job(i, r)
        light("alu_a alu_b y_t", "alu amux bmux")
        light(*{"pc": ("pc_alu", "pc"), "a": ("a_t a_alu", "a"), "0": ("", "")}[what.split()[0]])
        light(*{"rs2": ("rs_t rs_alu", "regs"), "imm": ("ir_imm imm_alu", "imm"), "4": ("", "")}[what.split()[-1]])
        if r["w_pc"]:
            light("y_pc", "pc")
        if r["w_take"]:
            light("cmp", "take")
        if r["w_rd"]:
            light("y_wb", "wmx")
    if r["w_rd"]:
        light("wb ir_rd", "regs")
    if st == "BRANCH":
        light("take", "take")
    # 图上点亮的线，必须和“一根一根换掉去试”的结果说同一件事
    for net, wires in {"rs": "rs_a rs_alu rs_m", "imm": "imm_alu", "alu_a": "alu_a", "alu_b": "alu_b", "alu_y": "y_a y_pc y_wb cmp", "load_data": "m_wb"}.items():
        lit = bool(on & set(wires.split()))
        if lit != u[net]:
            raise RuntimeError(f"{i['asm']} 的 {st}：图上 {net} 是 {lit}，仿真里试出来是 {u[net]}")

    y = num(r["alu_y"], addr)
    expr = f"{num(r['alu_a'], addr)} {SYM.get(pathlab.OPS[r['alu_op']], pathlab.OPS[r['alu_op']])} {num(r['alu_b'], addr and abs(rvsim.s32(r['alu_b'])) > 2047)}"
    word, taken = "" if r["rdata"] is None else f"{r['rdata']:08x}", bool(cyc[-1]["take"])
    big = rs1 in ("ra", "s0", "t0")
    if st == "FETCH":
        say = f"存储器收到地址 {num(r['pc'], True)}，交出 {word}，也就是 {i['asm']}。" + (f"它的第 19 – 15 位同时送到寄存器堆，沿一到就读 {rs1}。" if reads1 else "这条指令不读 rs1。")
        edge = "ir 收下这条指令" + (f"；寄存器堆读出 {rs1}" if reads1 else "")
    elif st == "DECODE":
        say = (f"寄存器堆给出 {rs1} = {num(r['rs'], big)}。" if r["w_a"] else "")
        if u["alu_y"]:
            say += f"ALU 算 {expr} = {y}" + ("，下一条指令的地址。" if r["w_pc"] else "，返回地址。" if name in ("jal", "jalr") else "。")
        else:
            say += "后面还要用 pc 算目标，先不动它，ALU 闲着。"
        say += f"同时把 rs2 的编号交给寄存器堆，沿一到就读 {rs2}。" if reads2 else ""
        edge = "；".join(([f"a ← {num(r['rs'], big)}"] if r["w_a"] else []) + ([f"pc ← {y}"] if r["w_pc"] else []) + ([f"{rd} ← {num(r['rd_data'], True)}"] if r["w_rd"] else [])
                        + ([f"寄存器堆读出 {rs2}"] if reads2 else [])) or "什么都不更新"
    elif st == "EXEC":
        give = f"寄存器堆给出 {rs2} = {num(r['rs'])}。" if reads2 else ""
        if name.startswith("b"):
            un = "（当作无符号数）" if name.endswith("u") else ""
            say = f"{give}ALU 比较 {num(r['alu_a'])} < {num(r['alu_b'], bool(un) and r['alu_b'] >> 31 == 1)}{un}，{'成立' if taken else '不成立'}。"
            edge = f"take ← {int(taken)}"
        elif r["w_a"]:
            say, edge = f"{give}ALU 算地址：{expr} = {y}。", f"a ← {y}，从现在起 a 里装的是地址"
        elif r["w_pc"]:
            say = f"ALU 算{'下一条指令的地址' if name == 'auipc' else '跳转目标'}：{expr} = {y}。"
            edge = f"pc ← {num(r['pc_next'], True)}"
        else:
            say, edge = f"{give}ALU 算 {expr} = {y}。", f"{rd} ← {num(r['rd_data'], addr)}"
    elif st == "MEM":
        at = num(r["addr"], True)
        if r["wstrb"]:
            say = f"地址是 a，要写的是 {rs2}。往 {at} 写 {r['wdata']:08x}，wstrb = {r['wstrb']:04b}" + ("，4 个字节全写。" if r["wstrb"] == 15 else f"，只写第 {r['a'] & 3} 字节。")
            edge = "存储器里的内容更新"
        else:
            say = f"地址是 a。存储器从 {at} 读出 {word}" + ("。" if name == "lw" else f"，lsu 取出第 {r['a'] & 3} 字节，补符号位。")
            edge = f"{rd} ← {num(r['rd_data'])}"
    else:
        say = f"take = {int(taken)}，所以 ALU 算的是 pc + {'imm' if taken else '4'}：{expr} = {y}。"
        edge = f"pc ← {num(r['pc_next'], True)}"
    vals = {"state": st, "pc": num(r["pc"], True), "maddr": num(r["addr"], True) if "addr" in on else "",
            "mdata": f"读 {word}" if st == "FETCH" or st == "MEM" and not r["wstrb"] else f"写 {r['wdata']:08x}" if st == "MEM" else "",
            "rs": f"{rs1 if st == 'DECODE' else rs2}={num(r['rs'], st == 'DECODE' and big)}" if u["rs"] else "",
            "a": num(r["a"], addr) if "a_t" in on else "", "imm": num(r["imm"], abs(rvsim.s32(r["imm"])) > 2047) if u["imm"] else "",
            "aluop": {"+": "加", "-": "减"}.get(pathlab.OPS[r["alu_op"]], "比较") if u["alu_y"] else "", "aluy": y if u["alu_y"] and not r["w_take"] else "",
            "wb": f"{rd} ← {num(r['rd_data'], addr and st != 'MEM')}" if r["w_rd"] else "",
            "take": f"take = {int(taken)}" if st == "BRANCH" else ("成立" if taken else "不成立") if r["w_take"] else ""}
    return {"st": st, "wires": sorted(on), "blocks": sorted(blocks), "vals": vals, "say": say, "edge": edge + "。"}


@gen("multi_steps")
def steps(pg, pos, kw, cap):
    first: dict = {}
    for i in cycles():
        first.setdefault(i["asm"].split()[0], i)
    data = [{"label": lab, "asm": first[n]["asm"], "steps": [step(first[n], k) for k in range(len(first[n]["cycles"]))]} for n, lab in PICK]
    return data_block("multi-steps", data) + f'<template id="multi-steps-svg">{pg.book.figs["multi_live"]().svg()}</template>'


# ─────────────────────────── 和单周期比 ───────────────────────────
def fpga(out: str) -> tuple[str, float | None]:
    """从 make fpga-… 的输出里取出资源和最高频率（放不下时频率是 None）。"""
    m = [ln for ln in out.split("\n") if "最高频率" in ln]
    return out.split("\n")[0], need(m[0], r"最高频率：([\d.]+)") if m else None


def cpi(dut: str = "", lat: int = 0) -> tuple[int, int]:
    """筛法程序（../pipe/prog/sieve.s）：(指令数, 周期数)。"""
    res = run(f"make -s vsim-sieve SRC=../pipe/prog/sieve.s{' DUT=' + dut if dut else ''}{f' PLUS=+lat={lat}' if lat else ''}", LAB)
    return need(res, r"：(\d+) 条指令", int), need(res, r"，(\d+) 个周期", int)


@gen("multi_compare")
def compare(pg, pos, kw, cap):
    area = {d: json.loads(run("make -s area JSON=1", d).out.splitlines()[-1]) for d in (SINGLE, LAB)}
    trans = {d: sum(r["transistors"] for r in rows) for d, rows in area.items()}
    scope = ["asic/Makefile", "asic/designs.txt", "cpu/common/*.sv", "cpu/single/*.sv", "cpu/multi/*.sv", "cpu/tb/synth_top.sv"]
    sky = {d: json.loads(runner.run(f"python3 -B ../tools/asic.py synth {n} --json", "asic", scope=scope).out.splitlines()[-1]) for d, n in ((SINGLE, "core_single"), (LAB, "core_multi"))}
    ice = {d: need(run("make fpga-ice40 NOMEM=1 SEEDS=1", d), r"逻辑单元 (\d+)", int) for d in (SINGLE, LAB)}
    _, brammhz = fpga(run("make fpga-ice40 BRAM=1", LAB).out)
    ecp = {d: fpga(run("make fpga-ecp5", d).out)[1] for d in (SINGLE, LAB)}
    n, c = cpi()
    mips = {SINGLE: ecp[SINGLE], LAB: ecp[LAB] * n / c}
    # 正文说：小一成多一点；iCE40 上只要三分之一；每秒做的指令不到单周期的一半
    if not (0.85 < trans[LAB] / trans[SINGLE] < 0.9 and ice[LAB] < 0.36 * ice[SINGLE] and mips[LAB] < 0.5 * mips[SINGLE]):
        return pg.error(f"multi_compare：{trans} {ice} {mips} 和正文的说法对不上")
    rows = [["晶体管（估计）", f"{trans[SINGLE]:,}", f"{trans[LAB]:,}"],
            ["sky130 标准单元的面积", f"{sky[SINGLE]['area']:,.0f} µm²", f"{sky[LAB]['area']:,.0f} µm²"],
            ["iCE40 HX8K，只放处理器", f"{ice[SINGLE]:,} 个逻辑单元", f"{ice[LAB]:,} 个逻辑单元，2 块 RAM"],
            ["iCE40 HX8K，连同 4 KiB 存储器", "接不了块 RAM", f"{brammhz:.1f} MHz"],
            ["ECP5-25，连同 64 个字的存储器", f"{ecp[SINGLE]:.1f} MHz", f"{ecp[LAB]:.1f} MHz"],
            ["CPI（筛法程序）", "1.00", f"{c / n:.2f}"],
            ["ECP5 上每秒执行的指令", f"{mips[SINGLE]:.1f} M 条", f"<b>{mips[LAB]:.1f} M 条</b>"]]
    return table(["", "单周期", "多周期"], rows, align=".rr") + '<p class="runcap">两颗处理器用同样的命令、同样的工具量。晶体管数和 sky130 面积都不含存储器。</p>'


ZH = {"regfile": "寄存器堆", "regfile_1r": "寄存器堆", "alu": "ALU", "lsu": "访存对齐", "decoder": "译码器", "core_single": "其余", "core_multi": "其余"}


@gen("multi_area")
def multi_area(pg, pos, kw, cap):
    val = {}
    for d in (SINGLE, LAB):
        for r in json.loads(run("make -s area JSON=1", d).out.splitlines()[-1]):
            val[ZH[r["module"]], d] = (r["transistors"], r["ff"])
    groups = ["寄存器堆", "ALU", "其余", "访存对齐", "译码器"]
    c = chart.group_col(groups, [("单周期", [val[g, SINGLE][0] for g in groups]), ("多周期", [val[g, LAB][0] for g in groups])],
                        title="各部分的晶体管数（估计，不算连线）", pw=600, h=280)
    total = [sum(val[g, d][0] for g in groups) for d in (SINGLE, LAB)]
    rows = [[g, f"{val[g, SINGLE][0]:,}", f"{val[g, LAB][0]:,}", f"{val[g, LAB][0] - val[g, SINGLE][0]:+,}"] for g in groups]
    return chart_figure(pg, [c], cap, ["部分", "单周期", "多周期", "相差"], rows + [["合计", f"{total[0]:,}", f"{total[1]:,}", f"{total[1] - total[0]:+,}"]], ident="multi_area")


# ─────────────────────────── CPI 和存储器的快慢 ───────────────────────────
@gen("multi_cpi")
def multi_cpi(pg, pos, kw, cap):
    d = json.loads(run("make -s cpi JSON=1", LAB).out.splitlines()[-1])
    base, best = d["rows"][0][1], d["rows"][3][1]
    # 正文说：没有等待时两处改进一起省下四分之一；每多等一个周期，四条线一起往上平移一个多
    if not (0.72 < best[0] / base[0] < 0.78 and all(1.0 < r[1][k + 1] - r[1][k] < 1.15 for r in d["rows"] for k in range(4))):
        return pg.error(f"multi_cpi：{d} 和正文的说法对不上")
    c = chart.line_chart([(n, v) for n, v in d["rows"]], [str(x) for x in d["lats"]], title="平均每条指令几个周期（41 个官方测试）", xlabel="存储器每次多等几个周期", pw=360, h=300)
    rows = [[n, *(f"{x:.2f}" for x in v)] for n, v in d["rows"]]
    return chart_figure(pg, [c], cap, ["处理器", *(f"等 {x}" for x in d["lats"])], rows, ident="multi_cpi")


@gen("multi_slow")
def multi_slow(pg, pos, kw, cap):
    """存储器读一次要 T 纳秒，平均每条指令各要多久。周期来自 OpenSTA（T = 0 … 6），CPI 来自仿真，两样乘起来是算的。"""
    res = json.loads(run("python3 -B speed.py sweep --cores single,multi --json", "cpu/pipe").out.splitlines()[-1])["cores"]
    p1, pm = ({int(t): v["period"] for t, v in res[c]["sky130"]["sta"].items()} for c in ("single", "multi"))
    if abs(p1[6] - p1[5] - 2) > 0.01 or abs(pm[6] - pm[5] - 1) > 0.01:
        return pg.error(f"multi_slow：T 每加 1 ns，单周期应当加 2 ns，多周期加 1 ns：{p1} {pm}")
    own, over = pm[0], pm[6] - 6                                          # 多周期：处理器自己要的周期；访存那一步除了存储器以外的时间
    n, c0 = cpi()
    c1 = cpi(lat=1)[1]

    def multi(t: float) -> tuple[float, int]:
        """挑一个最合适的时钟：等 w 个周期时，周期不能短于 own，也不能短于 (t + over) / (w + 1)。"""
        return min(((c0 + w * (c1 - c0)) / n * max(own, (t + over) / (w + 1)), w) for w in range(40))
    ts = [0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20]
    single = [p1[6] + 2 * (t - 6) if t > 6 else p1[t] for t in ts]
    mult = [multi(t)[0] for t in ts]
    cross = next(t / 10 for t in range(60, 400) if multi(t / 10)[0] < p1[6] + 2 * (t / 10 - 6))
    if not 6 < cross < 16 or not mult[0] > 2 * single[0]:
        return pg.error(f"multi_slow：交叉点在 {cross}，和正文的说法对不上")
    ch = chart.line_chart([("单周期", single), ("多周期", mult)], [str(t) for t in ts], title="平均每条指令要多少纳秒（sky130，筛法程序）", unit=" ns",
                          xlabel="存储器读一次要多少纳秒", pw=460, h=300)
    rows = [[f"{t} ns", f"{a:.1f} ns", f"{b:.1f} ns", str(multi(t)[1])] for t, a, b in zip(ts, single, mult)]
    note = (f'<p class="runcap">单周期的周期 = {p1[0]:.2f} ns + 2T。多周期的周期由自己的逻辑决定，{own:.2f} ns，存储器慢就多等几个周期。'
            f'两条线在 T ≈ {cross:.0f} ns 相交。周期用 OpenSTA 量（不算连线），CPI 用仿真量，两样相乘。</p>')
    return chart_figure(pg, [ch], cap, ["存储器", "单周期", "多周期", "每次等几个周期"], rows, ident="multi_slow", src="实测 + 计算") + note


@gen("multi_speed")
def multi_speed(pg, pos, kw, cap):
    """ECP5 上几颗处理器每秒执行多少条指令（频率 ÷ CPI）。"""
    rows, bars = [], []
    f1 = fpga(run("make fpga-ecp5", SINGLE).out)[1]
    rows.append(["单周期", f"{f1:.1f} MHz", "1.00", f"{f1:.1f} M"])
    bars.append(("单周期", f1))
    for name, dut in (("多周期", ""), ("多周期，预取", "alt/prefetch/core_multi.sv"), ("多周期，两样改进", "alt/both/core_multi.sv")):
        f = fpga(run("make fpga-ecp5" + (f" DUT={dut}" if dut else ""), LAB).out)[1]
        n, c = cpi(dut)
        rows.append([name, f"{f:.1f} MHz", f"{c / n:.2f}", f"{f * n / c:.1f} M"])
        bars.append((name, round(f * n / c, 1)))
    ch = chart.hbar_chart(bars, title="每秒执行多少百万条指令（ECP5，筛法程序）", unit=" M", w=640)
    return chart_figure(pg, [ch], cap, ["处理器", "最高频率", "CPI", "每秒执行的指令"], rows, ident="multi_speed")


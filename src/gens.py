"""Generated HTML fragments (`@gen name …`): data blocks for widgets, tables built from tool output."""
from __future__ import annotations

import json
import re
import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "book"))
import chart  # noqa: E402
import markup  # noqa: E402
import runner  # noqa: E402
from reg import gen  # noqa: E402


def data_block(ident: str, obj) -> str:
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return f'<script type="application/json" id="{ident}">{text}</script>'


def cell_counts(cwd: str, files: str, top: str, flow: str = "synth") -> dict[str, int]:
    """Synthesize with Yosys and return {cell type: count, 'cells': total} from `stat`."""
    cmd = f'yosys -q -p "read_verilog -sv {files}; {flow} -top {top}; tee -o build/_stat.txt stat" && cat build/_stat.txt'
    res = runner.run("mkdir -p build && " + cmd, cwd)
    counts: dict[str, int] = {}
    for line in res.out.split("\n"):
        m = re.match(r"\s+(\d+)\s+(cells|\$\w+|SB_\w+|TRELLIS_\w+|LUT\d|CCU2C|L6MUX21|PFUMX)\s*$", line)
        if m:
            counts[m.group(2)] = int(m.group(1))
    if "cells" not in counts:
        counts["cells"] = 0 if res.rc == 0 else -1
    return counts


def html_table(head: list[str], rows: list[list[str]], align: str = "") -> str:
    def cells(tag, row):
        return "".join(f'<{tag}{" class=" + chr(34) + "r" + chr(34) if k < len(align) and align[k] == "r" else ""}>{c}</{tag}>'
                       for k, c in enumerate(row))
    return ('<div class="tbl"><table><thead><tr>' + cells("th", head) + "</tr></thead><tbody>"
            + "".join("<tr>" + cells("td", r) + "</tr>" for r in rows) + "</tbody></table></div>")


@gen("mux4stats")
def mux4stats(pg, pos, kw, cap):
    """Three ways to write a 4:1 mux → cells after generic synthesis and after iCE40 LUT mapping."""
    rows = []
    for label, f in (("<code>case</code>", "mux4.sv"), ("<code>if</code> / <code>else if</code>", "alt/mux4_if.sv"),
                     ("两层二选一", "alt/mux4_tree.sv")):
        g = cell_counts("labs/c03_comb", f, "mux4", "synth")
        l = cell_counts("labs/c03_comb", f, "mux4", "synth_ice40")
        detail = "、".join(f"{v} 个 <code>{escape(k)}</code>" for k, v in sorted(g.items(), key=lambda kv: -kv[1]) if k != "cells")
        rows.append([label, f"<code>{f}</code>", str(g["cells"]), detail, str(l.get("SB_LUT4", l["cells"]))])
    return html_table(["写法", "文件", "通用门（个）", "其中", "iCE40 的 LUT4（个）"], rows, align="..r.r")


def chart_figure(pg, charts: list[str], cap: str, head: list[str], rows: list[list[str]], ident: str | None = None) -> str:
    """Charts as one numbered figure, followed by a fold with the same numbers as a table."""
    fig = markup.figure(pg, "".join(charts), cap, cls="chart", ident=ident, src="实测数据", zoom=False)
    table = html_table(head, rows, align="." + "r" * (len(head) - 1))
    return fig + f'<details class="datatable"><summary>这张图的数据表</summary>{table}</details>'


@gen("adderstats")
def adderstats(pg, pos, kw, cap):
    """Depth and gate count of three adders for N = 8 … 64, measured with Yosys (`make depth-…`)."""
    sizes = [8, 16, 32, 64]
    kinds = [("ripple", "行波进位"), ("plus", "直接写 +"), ("ksa", "Kogge-Stone")]
    depth, cells = {}, {}
    for key, _ in kinds:
        for n in sizes:
            res = runner.run(f"make -s depth-{key} N={n}", "labs/c04_arith")
            d = re.search(r"length=(\d+)", res.out)
            c = re.search(r"(\d+) cells", res.out)
            if not d or not c:
                return pg.error(f"adderstats：{key} N={n}\n{res.out[-400:]}")
            depth[key, n], cells[key, n] = int(d.group(1)), int(c.group(1))
    xs = [str(n) for n in sizes]
    c1 = chart.line_chart([(name, [depth[key, n] for n in sizes]) for key, name in kinds], xs, title="最长路径上的逻辑级数", xlabel="位数 N", unit=" 级", pw=190)
    c2 = chart.line_chart([(name, [cells[key, n] for n in sizes]) for key, name in kinds], xs, title="用掉的门数", xlabel="位数 N", unit=" 个", pw=190)
    rows = [[f"{name}（<code>{key}.sv</code>）", *[f"{depth[key, n]} 级 / {cells[key, n]} 门" for n in sizes]] for key, name in kinds]
    return chart_figure(pg, [c1, c2], cap, ["加法器", *[f"N = {n}" for n in sizes]], rows, ident="adderstats")


@gen("mulstats")
def mulstats(pg, pos, kw, cap):
    """Depth and gate count of a combinational adder, multiplier and divider for N = 8 … 32 (`make depth-…`)."""
    sizes = [8, 16, 32]
    kinds = [("plus", "加法 a + b"), ("mul", "乘法 a * b"), ("div", "除法 a / b、a % b")]
    depth, cells = {}, {}
    for key, _ in kinds:
        for n in sizes:
            res = runner.run(f"make -s depth-{key} N={n}", "labs/c04_arith")
            d = re.search(r"length=(\d+)", res.out)
            c = re.search(r"(\d+) cells", res.out)
            if not d or not c:
                return pg.error(f"mulstats：{key} N={n}\n{res.out[-400:]}")
            depth[key, n], cells[key, n] = int(d.group(1)), int(c.group(1))
    # the prose: a 32-bit multiplier is 20 – 35 adders' worth of gates and about twice as deep; a divider costs about as many
    # gates as a multiplier but is more than ten times deeper; quadrupling the gates when the width doubles
    ok = (20 < cells["mul", 32] / cells["plus", 32] < 35 and 1.5 < depth["mul", 32] / depth["plus", 32] < 3
          and depth["div", 32] > 10 * depth["mul", 32] and 0.8 < cells["div", 32] / cells["mul", 32] < 1.6
          and 3.5 < cells["mul", 32] / cells["mul", 16] < 4.6 and depth["div", 32] > 500)
    if not ok:
        return pg.error(f"mulstats：级数 {depth}，门数 {cells}，和正文的说法对不上")
    xs = [str(n) for n in sizes]
    c1 = chart.line_chart([(name, [depth[key, n] for n in sizes]) for key, name in kinds], xs, title="最长路径上的逻辑级数", xlabel="位数 N", unit=" 级", pw=190)
    c2 = chart.line_chart([(name, [cells[key, n] for n in sizes]) for key, name in kinds], xs, title="用掉的门数", xlabel="位数 N", unit=" 个", pw=190)
    rows = [[f"{name}（<code>{key}.sv</code>）", *[f"{depth[key, n]} 级 / {cells[key, n]} 门" for n in sizes]] for key, name in kinds]
    return chart_figure(pg, [c1, c2], cap, ["运算", *[f"N = {n}" for n in sizes]], rows, ident="mulstats")


@gen("mulseqcmp")
def mulseqcmp(pg, pos, kw, cap):
    """One 16-bit multiplication done in a single cycle (c05 mulreg) vs over 16 cycles (c06 mulseq): size and time on iCE40."""
    def fmax(name: str, folder: str):
        res = runner.run(f"make -s fmax-{name}", folder)
        lc = re.search(r"ICESTORM_LC:\s+(\d+)/", res.out)
        mhz = re.search(r"Max frequency[^:]*:\s*([\d.]+) MHz", res.out)
        return (int(lc.group(1)), float(mhz.group(1))) if lc and mhz else None
    one, many = fmax("mulreg", "labs/c05_ff"), fmax("mulseq", "labs/c06_fsm")
    sim = runner.run("make -s sim-mulseq", "labs/c06_fsm")
    cyc = re.search(r"每次 (\d+) 拍", sim.out)
    if not one or not many or not cyc:
        return pg.error(f"mulseqcmp：没有读到数字\n{sim.out[-300:]}")
    n = int(cyc.group(1))
    t1, tn = 1000 / one[1], n * 1000 / many[1]
    # the prose: about a seventh of the logic cells, about seven or eight times the time
    if not (5 < one[0] / many[0] < 10 and 5 < tn / t1 < 10 and many[1] > 1.5 * one[1]):
        return pg.error(f"mulseqcmp：{one} / {many}，{n} 拍，和正文的说法对不上")
    rows = [["<code>mulreg</code>：一拍做完（第 5 章）", f"{one[0]}", f"{one[1]:.0f} MHz", "1 拍", f"{t1:.0f} ns"],
            ["<code>mulseq</code>：一拍做一位", f"{many[0]}", f"{many[1]:.0f} MHz", f"{n} 拍", f"{tn:.0f} ns"]]
    return (html_table(["16 位乘法器", "逻辑单元", "最高频率", "做一次乘法", "折合时间"], rows, align=".rrrr")
            + '<p class="supsum">iCE40 HX8K，<code>make fmax-mulreg</code>（在 labs/c05_ff 下）和 <code>make fmax-mulseq</code>。'
              "折合时间 = 拍数 ÷ 最高频率。</p>")


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import rvasm  # noqa: E402
import rvsim  # noqa: E402


@gen("rvexamples")
def rvexamples(pg, pos, kw, cap):
    """Example instructions for the decoder widget, assembled by rvasm at build time."""
    items = [("add a0, a1, a2", 0), ("sub a0, a1, a2", 0), ("addi sp, sp, -16", 0), ("srai t0, t0, 4", 0), ("lw ra, 12(sp)", 0),
             ("sw ra, 12(sp)", 0), ("bge t1, t0, 12", 20), ("jal ra, 44", 24), ("lui a0, 0xDEADC", 0), ("jalr zero, 0(ra)", 0),
             ("addi zero, zero, 0", 0), ("ebreak", 0)]
    data = []
    for text, pc in items:
        word = rvasm.encode_one(text, pc)
        data.append([rvsim.disasm(word), word])
    return data_block("data-rvdecode", data)


@gen("pseudotable")
def pseudotable(pg, pos, kw, cap):
    """What the assembler really emits for each pseudo-instruction (assembled, then disassembled)."""
    items = [("nop", "什么也不做"), ("li a0, 5", "装入一个小常数"), ("li a0, 0xDEADBEEF", "装入任意 32 位常数"), ("mv a0, a1", "复制寄存器"),
             ("not a0, a1", "按位取反"), ("neg a0, a1", "取负"), ("seqz a0, a1", "a1 等于 0 则 a0 = 1"), ("la a0, L", "装入标号的地址（相对 PC）"),
             ("j L", "无条件跳转"), ("jal L", "调用函数：返回地址存进 ra"), ("ret", "从函数返回"), ("beqz a0, L", "等于 0 就跳"),
             ("bgt a0, a1, L", "大于就跳：其实是交换操作数的 blt"), ("ble a0, a1, L", "小于等于就跳：交换操作数的 bge")]
    rows = []
    for text, what in items:
        img = rvasm.assemble(f"{text}\nnop\nL: ebreak\n")
        words = img.words[:-2]
        real = []
        for i, w in enumerate(words):
            d = rvsim.disasm(w, 4 * i).replace(f"0x{4 * (len(words) + 1):x}", "L")
            real.append(f"<code>{escape(d)}</code>")
        rows.append([f"<code>{escape(text)}</code>", "<br>".join(real), what])
    return html_table(["你写的（伪指令）", "汇编器实际生成的", "用途"], rows)


@gen("dptrace")
def dptrace(pg, pos, kw, cap):
    """Control signals of one instruction of each kind, printed by the real decoder (make decode-kinds)."""
    import rvctrl
    res = runner.run("make -s decode-kinds > /dev/null && cat build/kinds.dec", "cpu")
    rows = rvctrl.parse(res.out)
    if res.rc or len(rows) < 10:
        return pg.error(f"dptrace：{res.out[-400:]}")
    return data_block("data-dptrace", rows)


CPU_PROGS = "sum fib li bytes call hello arith mem branch jump".split()


@gen("cpucover")
def cpucover(pg, pos, kw, cap):
    """Functional coverage of three program groups, counted by the ISS (tools/rvcover.py)."""
    import rvcover
    import rvgen
    official = sorted((markup.ROOT / "cpu" / "riscv-tests" / "hex").glob("*.hex"))
    examples = [rvasm.assemble((markup.ROOT / "cpu" / "prog" / f"{n}.s").read_text()).words for n in CPU_PROGS]
    rnd = [rvasm.assemble(rvgen.generate(seed, 300)).words for seed in range(1, 21)]
    cols = [rvcover.count(official), rvcover.count(examples), rvcover.count(rnd)]
    rows = []
    for ev in rvcover.EVENTS:
        cells = [ev]
        for c in cols:
            cells.append(f'<span class="no">0</span>' if c[ev] == 0 else f"{c[ev]:,}")
        rows.append(cells)
    return html_table(["情形", "官方 40 个测试", "10 个示例程序", "随机 20 × 300"], rows, align=".rrr")


@gen("cpubugs")
def cpubugs(pg, pos, kw, cap):
    """Which line of defence catches which one-line CPU bug: every cell is a real run (same runs as tools/cpumatrix.py)."""
    import cpumatrix
    core = kw.get("core", "rv32_single")
    extra = "" if core == "rv32_single" else f" CORE={core}"
    yes = lambda t: f'<span class="yes">✓</span> {t}'          # noqa: E731
    no = '<span class="no">✗</span> 漏掉'
    rows = []
    for bug, num, what in cpumatrix.BUGS[core]:
        cells = [f"<b>{num}</b>　" + re.sub(r"`([^`]+)`", r"<code>\1</code>", what)]
        for _, cmd, pat, fmt in cpumatrix.methods(core):
            depth = f" DEPTH={cpumatrix.FV_DEPTH[core]}" if cmd == "fv" and core != "rv32_single" else ""
            res = runner.run(f"make -s {cmd}{extra} BUG={bug}{depth}", "cpu", timeout=3600)
            m = re.search(pat, res.out)
            hung = re.search(r"\*\*\* \[(?:run|cosim)-(\w+)\]", res.out) if "超时" in res.out else None
            late = "没有停机" in res.out
            if res.rc and not m and not hung and not late:
                return pg.error(f"cpubugs：{cmd} BUG={bug}\n{res.out[-500:]}")
            how = (f"<code>{m.group(1)}</code>" if cmd == "fv" else fmt.format(*m.groups())) if m else (f"{hung.group(1)} 不停机" if hung else "不停机")
            cells.append(no if not res.rc else yes(how))
        rows.append(cells)
    head = ["改了一处的处理器"] + [t.replace(" / ", "<br>") for t, *_ in cpumatrix.methods(core)]
    return html_table(head, rows)


PIPE_PROGS = "indep hz_data hz_load hz_branch sum_nop".split()
STAGE_ROLE = {"IF": "io", "ID": "ctl", "EX": "comb", "MEM": "mem", "WB": "seq"}


@gen("pipeview")
def pipeview_gen(pg, pos, kw, cap):
    """Pipeline diagram (instruction × cycle) drawn from the per-cycle log of a real simulation (make pipe-NAME)."""
    from figlib import Fig, tw
    prog, flags = kw["prog"], kw.get("flags", "")
    cmd = f"make -s pipe-{prog} CORE={kw.get('core', 'rv32_pipe')}" + (f" {flags}" if flags else "")
    res = runner.run(cmd + " VIEW=--json", "cpu", timeout=600)
    try:
        d = json.loads(res.out[res.out.index("{"):])
    except ValueError:
        return pg.error(f"pipeview {prog}：{res.out[-400:]}")
    t0, t1 = int(kw.get("t0", 1)), min(int(kw.get("t1", 16)), d["cycles"])
    rows = [(k, r) for k, r in enumerate(d["rows"]) if any(t0 <= int(t) <= t1 for t in r["stages"])]
    if "rows" in kw:
        rows = rows[:int(kw["rows"])]
    index = {k: n for n, (k, _) in enumerate(rows)}
    lab_w = max(tw(r["text"], 11.5, mono=True) for _, r in rows) + 54
    n = t1 - t0 + 1
    cw = min(48.0, (812 - lab_w) / n)
    rh, top = 28, 34
    W, H = lab_w + n * cw + 8, top + len(rows) * rh + 44
    f = Fig(W, H)
    X = lambda t: lab_w + (t - t0) * cw                       # noqa: E731
    Y = lambda k: top + k * rh                                # noqa: E731
    f.text(lab_w - 10, 18, "时钟周期 →", 11, "f-ink2", anchor="end")
    for t in range(t0, t1 + 1):
        hot = t in d["stalls"] or t in d["redirects"] or t in d.get("traps", [])
        f.text(X(t) + cw / 2, 18, str(t), 11.5, "t-hot" if hot else "f-ink2", mono=True, weight=700 if hot else 500)
        f.line(X(t), top - 6, X(t), top + len(rows) * rh, role="line", width=1)
    f.line(X(t1 + 1), top - 6, X(t1 + 1), top + len(rows) * rh, role="line", width=1)
    for k, (_, r) in enumerate(rows):
        dead = r["killed"] is not None
        y = Y(k)
        f.text(8, y + rh / 2, f"{r['pc']:04x}", 10.5, "f-ink2", anchor="start", mono=True)
        f.text(46, y + rh / 2, r["text"], 11.5, "f-ink2" if dead else "f-ink", anchor="start", mono=True,
               extra=' text-decoration="line-through"' if dead else "")
        prev = None
        for t in range(t0, t1 + 1):
            st = r["stages"].get(str(t))
            if st is None:
                if dead and t == r["killed"] + 1:
                    f.text(X(t) + cw / 2, y + rh / 2, "✕", 14, "t-hot", weight=700)
                prev = None
                continue
            role = STAGE_ROLE[st]
            held = prev == st
            f.rect(X(t) + 2, y + 3, cw - 4, rh - 6, f"f-{role}", 5,
                   'stroke-width="1.3"' + (' stroke-dasharray="4 3"' if held else "") + (' opacity="0.45"' if dead else ""))
            f.text(X(t) + cw / 2, y + rh / 2, st, 11, f"t-{role}", mono=True, weight=700, extra=' opacity="0.55"' if dead else "")
            prev = st
    for k, (_, r) in enumerate(rows):                       # forwarding arrows on top of the cells
        for t, operand, src, src_row in r["fwd"]:
            if not (t0 <= t <= t1) or src_row not in index:
                continue
            x = X(t) + cw / 2 + (-15 if src == "MEM" else 15)
            f.wire((x, Y(index[src_row]) + rh - 5), "v", Y(k) + 5, role="hot", width=1.8)
    ly = top + len(rows) * rh + 24
    lx = 8.0
    for st, role in STAGE_ROLE.items():
        f.rect(lx, ly - 9, 34, 18, f"f-{role}", 5, 'stroke-width="1.3"')
        f.text(lx + 17, ly, st, 10.5, f"t-{role}", mono=True, weight=700)
        lx += 40
    lx += 10
    notes = []
    if any(r["fwd"] for _, r in rows):
        f.wire((lx + 6, ly - 9), "v", ly + 9, role="hot", width=1.8)
        notes.append((lx + 16, "转发：上面那条指令的结果直接送到 EX"))
        lx += 16 + tw(notes[-1][1], 11) + 18
    if d["stalls"] and any(t0 <= t <= t1 for t in d["stalls"]):
        f.rect(lx, ly - 9, 34, 18, "f-ctl", 5, 'stroke-width="1.3" stroke-dasharray="4 3"')
        notes.append((lx + 40, "虚线框：停在原地等一拍"))
        lx += 40 + tw(notes[-1][1], 11) + 18
    if any(r["killed"] is not None for _, r in rows):
        f.text(lx + 6, ly, "✕", 14, "t-hot", weight=700)
        notes.append((lx + 18, "作废"))
    for x, text in notes:
        f.text(x, ly, text, 11, "f-ink2", anchor="start")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=kw.get("id"), src=f"实测 · {cmd}")


@gen("pipecover")
def pipecover(pg, pos, kw, cap):
    """Pipeline-relevant situations in four program groups, counted on the ISS (tools/rvcover.py --pipe)."""
    import rvcover
    import rvgen
    official = sorted((markup.ROOT / "cpu" / "riscv-tests" / "hex").glob("*.hex"))
    examples = [rvasm.assemble((markup.ROOT / "cpu" / "prog" / f"{n}.s").read_text()).words for n in CPU_PROGS + PIPE_PROGS]
    rnd = [rvasm.assemble(rvgen.generate(seed, 300)).words for seed in range(1, 21)]
    rnd0 = [rvasm.assemble(rvgen.generate(seed, 300, 0.1)).words for seed in range(1, 21)]
    cols = [rvcover.count_pipe(g) for g in (official, examples, rnd, rnd0)]
    # the counts come from a model of the pipeline on the ISS; hold them against what the RTL really did (make cpi)
    res = runner.run("make -s cpi CORE=rv32_pipe CPIFLAGS=--json", "cpu", timeout=1800)
    try:
        rtl = {r["name"]: r for r in json.loads(res.out[res.out.index("["):])}
    except ValueError:
        return pg.error(f"pipecover：{res.out[-300:]}")
    ev = rvcover.PIPE_EVENTS
    for c, names in ((cols[0], ["官方测试"]), (cols[1], CPU_PROGS + PIPE_PROGS), (cols[2], ["随机指令流"])):
        stalls, redirects = sum(rtl[n]["stalls"] for n in names), sum(rtl[n]["redirects"] for n in names)
        if (c[ev[5]] + c[ev[6]], c[ev[8]]) != (stalls, redirects):
            return pg.error(f"pipecover：模拟器上数出的停顿 / 改向 {c[ev[5]] + c[ev[6]]} / {c[ev[8]]} 和 RTL 的 {stalls} / {redirects} 对不上（{names[0]}…）")
    rows = []
    for ev in rvcover.PIPE_EVENTS:
        rows.append([ev] + [f'<span class="no">0</span>' if c[ev] == 0 else f"{c[ev]:,}" for c in cols])
    return html_table(["情形", "官方 40 个测试", "15 个示例程序", "随机 20 × 300", "随机 20 × 300<br><code>X0=0.1</code>"], rows, align=".rrrr")


@gen("cpichart")
def cpichart(pg, pos, kw, cap):
    """Where every cycle of the pipelined CPU goes, per program (make cpi): stacked bars + the same numbers as a table."""
    res = runner.run("make -s cpi CORE=rv32_pipe CPIFLAGS=--json", "cpu", timeout=1800)
    try:
        data = json.loads(res.out[res.out.index("["):])
    except ValueError:
        return pg.error(f"cpichart：{res.out[-400:]}")
    if res.rc:
        return pg.error(f"cpichart：周期数和账目对不上\n{res.out[-400:]}")
    skip = set(kw.get("skip", "").split(","))
    data = [r for r in data if r["name"] not in skip]
    bars, table = [], []
    for r in data:
        n = r["insns"]
        name = r["name"] + (f" ×{r['n']}" if r["n"] > 1 else "")
        bars.append((name, [1.0, 2 * r["redirects"] / n, r["stalls"] / n, 4 * r["n"] / n]))
        table.append([name, f"{n:,}", f"{r['cycles']:,}", str(4 * r["n"]), str(r["stalls"]), f"{r['redirects']} × 2", f"{r['cycles'] / n:.2f}"])
    art = chart.stack_hbar(bars, ["指令本身", "改向冲掉的", "停顿", "开头填满流水线"], title="每条指令平均用了几个周期（CPI）", w=660)
    return chart_figure(pg, [art], cap, ["程序", "指令", "周期", "开头", "停顿", "改向", "CPI"], table, ident=kw.get("id", "cpi"))


@gen("cpudepth")
def cpudepth(pg, pos, kw, cap):
    """Single-cycle vs pipelined core: logic depth (make depth), cells and flip-flops (make synth)."""
    rows = []
    names = {"rv32_single": "单周期 <code>rv32_single</code>", "rv32_pipe": "五级流水 <code>rv32_pipe</code>",
             "rv32_core": "五级流水 + 陷入 <code>rv32_core</code>"}
    for core in kw.get("cores", "rv32_single,rv32_pipe").split(","):
        name = names[core]
        extra = "" if core == "rv32_single" else f" CORE={core}"
        d = runner.run(f"make -s depth{extra}", "cpu", timeout=1800)
        s = runner.run(f"make -s synth{extra}", "cpu", timeout=1800)
        m = re.search(r"(\d+) 级门", d.out)
        c = re.search(r"^\s*(\d+) cells$", s.out, re.M)
        ffs = sum(int(x) for x in re.findall(r"^\s*(\d+)\s+\$_S?DFFE?_\w+\s*$", s.out, re.M))
        if not m or not c:
            return pg.error(f"cpudepth {core}：{d.out[-300:]}{s.out[-300:]}")
        rows.append([name, f"{int(m.group(1))} 级", f"{int(c.group(1)):,}", f"{ffs:,}"])
    return html_table(["处理器", "最长组合路径", "单元总数", "其中触发器"], rows, align=".rrr")


@gen("cpuspeed")
def cpuspeed(pg, pos, kw, cap):
    """Time = cycles × logic depth, single-cycle vs pipeline, for one small loop and for the 40 official tests."""
    depth = {}
    for core in ("rv32_single", "rv32_pipe"):
        d = runner.run("make -s depth" + ("" if core == "rv32_single" else f" CORE={core}"), "cpu", timeout=1800)
        m = re.search(r"(\d+) 级门", d.out)
        if not m:
            return pg.error(f"cpuspeed：{d.out[-300:]}")
        depth[core] = int(m.group(1))
    rows = []
    for label, cmd, pat in (("<code>sum</code>（3 条指令的循环）", "run-sum", r"共 (\d+) 个周期"),
                            ("官方测试 40 个", "riscv-tests SELFCHECK=1", r"（(\d+) 个周期）")):
        cyc = {}
        for core in depth:
            r = runner.run(f"make -s {cmd}" + ("" if core == "rv32_single" else f" CORE={core}"), "cpu", timeout=1800)
            m = re.search(pat, r.out)
            if not m:
                return pg.error(f"cpuspeed：{cmd} {core}\n{r.out[-300:]}")
            cyc[core] = int(m.group(1))
        t1, t2 = cyc["rv32_single"] * depth["rv32_single"], cyc["rv32_pipe"] * depth["rv32_pipe"]
        rows.append([label, f"{cyc['rv32_single']:,} × {depth['rv32_single']} = {t1:,}", f"{cyc['rv32_pipe']:,} × {depth['rv32_pipe']} = {t2:,}", f"{t1 / t2:.2f} 倍"])
    return html_table(["程序", "单周期：周期数 × 级数", "五级流水：周期数 × 级数", "流水线的速度是单周期的"], rows, align=".rrr")


@gen("simspeed")
def simspeed(pg, pos, kw, cap):
    """The same C program on the ISS, Icarus Verilog and Verilator: how much each ran and how fast (make speed)."""
    res = runner.run("make -s speed SPEEDFLAGS=--json", "soc", timeout=1800)
    try:
        data = json.loads(res.out[res.out.index("["):])
    except ValueError:
        return pg.error(f"simspeed：{res.out[-400:]}")
    icarus = next(r["n"] / r["secs"] for r in data if r["name"].startswith("Icarus"))
    rows = []
    for r in data:
        rate = r["n"] / r["secs"]
        rel = f"{rate / icarus:,.0f} 倍" if r["what"] == "周期" and not r["name"].startswith("Icarus") else ("1" if r["name"].startswith("Icarus") else "—")
        rows.append([escape(r["name"]), f"{r['n']:,} 个{r['what']}", f"{r['secs']:.2f} 秒", f"{rate / 1000:,.0f} 千{r['what']}", rel])
    return html_table(["运行方式", "跑了多少", "用时", "每秒", "周期数 / 秒，以 Icarus 为 1"], rows, align=".rrrr")


_CHEAT: dict[str, dict] = {}


@gen("cheat")
def cheat(pg, pos, kw, cap):
    """One example of the cheat sheet: a module of labs/x2_cheat/cheat.sv and, under it, what Yosys made of it."""
    name = pos[0]
    src = kw.get("file", "labs/x2_cheat/cheat.sv")            # any lab file works: @gen cheat ff_t file=labs/c00_logic/ffzoo.sv
    folder, fname = src.rsplit("/", 1)
    if src not in _CHEAT:
        up = "/".join([".."] * (folder.count("/") + 1))
        res = runner.run(f"python3 -B {up}/tools/svcells.py {fname} --json", folder)
        try:
            _CHEAT[src] = {c["module"]: c for c in json.loads(res.out)}
        except ValueError:
            return pg.error(f"cheat：svcells.py 没有给出 JSON\n{res.out[-400:]}")
    c = _CHEAT[src].get(name)
    if c is None or c.get("error"):
        return pg.error(f"cheat {name}：{(c or {}).get('error', '没有这个模块')}")
    code = markup.d_code(pg, ["noln"], {"file": src, "from": rf"^module {name}\b", "to": "^endmodule"}, "")

    def one(x):
        dims = [f"{x['width']} 位"] if x["width"] else []
        if x.get("ways"):
            dims.append(f"{x['ways']} 路")
        return f'<span>{escape(x["name"])}{" <i>" + "，".join(dims) + "</i>" if dims else ""} × {x["count"]}</span>'
    made = "".join(one(x) for x in c["cells"]) or "<span>只有连线，没有任何元件</span>"
    return f'<div class="cheat">{code}<p class="made"><b>综合成</b>{made}</p></div>'


@gen("supportmatrix")
def supportmatrix(pg, pos, kw, cap):
    """SystemVerilog feature × tool matrix, measured by labs/x1_support/probe.py (every cell is a real tool run)."""
    res = runner.run("python3 -B probe.py --json", "labs/x1_support", timeout=3600)
    try:
        rows = json.loads(res.out[res.out.index("["):])
    except ValueError:
        return pg.error(f"supportmatrix：probe.py 没有给出 JSON\n{res.out[-400:]}")
    import importlib.util
    spec = importlib.util.spec_from_file_location("svprobe", Path(__file__).resolve().parents[1] / "labs" / "x1_support" / "probe.py")
    probe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)
    tools = [("iverilog", "Icarus", "仿真"), ("verilator_lint", "Verilator", "lint"), ("verilator_sim", "Verilator", "仿真"),
             ("yosys", "Yosys", "自带前端"), ("yosys_slang", "Yosys", "slang 前端")]
    # Verilator lint also comments on the little test bench wrapped around each feature (a clock with an initial value,
    # an unused output …).  Those remarks are not about the feature, so they are not shown as notes.
    tb_noise = ("PROCASSINIT", "UNUSEDSIGNAL", "ZERODLY", "WIDTHTRUNC")
    for r in rows:
        for key, _, _ in tools:
            if key in r and any(w in r[key].get("note", "") for w in tb_noise):
                r[key]["note"] = ""
    part = kw.get("part", "table")
    if part == "table":
        o = ['<div class="tbl sup"><table><thead><tr><th>写法</th>' + "".join(f"<th>{a}<small>{b}</small></th>" for _, a, b in tools) + "</tr></thead><tbody>"]
        fails = 0
        for group, flag in (("设计里用的写法（要过综合）", True), ("只在测试台里用的写法", False)):
            o.append(f'<tr class="grp"><td colspan="{len(tools) + 1}">{group}</td></tr>')
            for r in rows:
                if r["synth"] != flag:
                    continue
                tds = []
                for key, _, _ in tools:
                    if key not in r:
                        tds.append('<td class="na">—</td>')
                    elif r[key]["ok"]:
                        tds.append('<td class="ok">✓' + ('<sup>注</sup>' if r[key].get("note") else "") + "</td>")
                    else:
                        fails += 1
                        tds.append(f'<td class="no">✗<sup>{fails}</sup></td>')
                o.append(f"<tr><td>{escape(r['title'])}</td>{''.join(tds)}</tr>")
        o.append("</tbody></table></div>")
        n_ok = sum(1 for r in rows for k, _, _ in tools if k in r and r[k]["ok"])
        n_all = sum(1 for r in rows for k, _, _ in tools if k in r)
        o.append(f'<p class="supsum">{len(rows)} 种写法 × 5 种用法，共 {n_all} 次实测：{n_ok} 次通过，{n_all - n_ok} 次不通过。✗ 右上角的编号对应下面“原话”一表的行号。</p>')
        return "".join(o)
    if part == "why":
        out, k = [], 0
        for flag in (True, False):
            for r in rows:
                if r["synth"] != flag:
                    continue
                for key, a, b in tools:
                    if key in r and not r[key]["ok"]:
                        k += 1
                        out.append([str(k), escape(r["title"]), f"{a} {b}", f"<code class='msg'>{escape(r[key]['why'])}</code>"])
        return html_table(["", "写法", "工具", "工具的原话（第一行报错）"], out).replace('class="tbl"', 'class="tbl supwhy"')
    if part == "notes":
        out = []
        for r in rows:
            for key, a, b in tools:
                if key in r and r[key]["ok"] and r[key].get("note"):
                    out.append([escape(r["title"]), f"{a} {b}", f"<code class='msg'>{escape(r[key]['note'])}</code>"])
        return html_table(["写法", "工具", "通过了，但工具多说了一句"], out).replace('class="tbl"', 'class="tbl supwhy"')
    if part == "src":
        o = []
        for r in rows:
            title, synth, src = probe.FEATURES[r["name"]]
            o.append(f'<details class="fold"><summary>{escape(title)}</summary><div class="in">'
                     + markup.code_block(src, "sv", f"labs/x1_support/probe.py · {r['name']}") + "</div></details>")
        return "".join(o)
    return pg.error(f"supportmatrix：part={part}？")


def _page_counts(book) -> dict[str, dict[str, int]]:
    """Per-chapter numbers read back from the built pages (the chips in each page's header)."""
    out = {}
    for c in book.chapters:
        f = Path(__file__).resolve().parents[1] / "book" / c["file"]
        d = {"fig": 0, "lab": 0, "run": 0, "built": f.exists()}
        if f.exists():
            head = f.read_text(encoding="utf-8")
            i = head.find('<header class="hero">')
            head = head[i:i + 8000]
            for key, word in (("lab", "个实验"), ("fig", "张图"), ("run", "段实测输出")):
                m = re.search(r"<b>(\d+)</b> " + word, head)
                d[key] = int(m.group(1)) if m else 0
        out[c["id"]] = d
    return out


@gen("homehero")
def homehero(pg, pos, kw, cap):
    """The landing page's header: what the series is, with totals counted from the built chapters."""
    book = pg.book
    n = _page_counts(book)
    chs = [c for c in book.chapters if c["id"][0] == "c"]
    tot = {k: sum(n[c["id"]][k] for c in book.chapters) for k in ("fig", "lab", "run")}
    hours = sum(c["minutes"] for c in chs) / 60
    first = book.href(pg.ch, chs[0]["id"])
    chips = [f'<span class="chip"><b>{len(chs)}</b> 章 + <b>{len(book.chapters) - len(chs)}</b> 个附录</span>', f'<span class="chip">约 <b>{hours:.0f}</b> 小时</span>',
             f'<span class="chip"><b>{tot["lab"]}</b> 个实验</span>', f'<span class="chip"><b>{tot["fig"]}</b> 张图</span>',
             f'<span class="chip"><b>{tot["run"]}</b> 段实测输出</span>']
    chips += [f'<span class="chip tool">{t}</span>' for t in ("iverilog", "verilator", "yosys", "sby", "nextpnr", "riscv-gcc")]
    return ('<header class="hero homehero"><div class="kicker"><span class="no">SystemVerilog × RV32</span><span>开源 EDA 实战教程</span></div>'
            '<h1>从一根导线，做到一颗跑 C 程序的处理器</h1>'
            '<p class="lead">从晶体管和触发器讲起，每章做出一样东西：选择器、ALU、串口、FIFO、单周期 CPU、五级流水、中断，然后是一个能在 FPGA 上运行 C 程序的片上系统，最后把它综合到一个真实的开源工艺库，看它做成芯片有多大、多快。'
            '全程只用开源工具；书里的每一段终端输出、每一张波形和原理图，都是构建网页时把随课代码实际运行一遍得到的。</p>'
            f'<div class="meta">{"".join(chips)}</div>'
            f'<div class="cta"><a class="go" href="{first}">从第 0 章开始 →</a><a class="ghost" href="#toc">看目录</a>'
            f'<span class="prog">已完成 <b id="done-count">0</b> / {len(book.chapters)}</span></div></header>')


@gen("toc")
def toc(pg, pos, kw, cap):
    """The table of contents: one block per part, one card per chapter."""
    book = pg.book
    n = _page_counts(book)
    o = []
    for part in book.parts:
        chs = [c for c in book.chapters if c["part"] == part["id"]]
        if not chs:
            continue
        o.append(f'<section class="tocpart"><div class="ph"><i>{part["no"]}</i><h3>{escape(part["title"])}</h3><p>{escape(part["desc"])}</p></div><div class="cards">')
        for c in chs:
            d = n[c["id"]]
            num = c["no"]
            meta = []
            if c.get("minutes"):
                meta.append(f'{c["minutes"]} 分钟')
            if d["lab"]:
                meta.append(f'{d["lab"]} 个实验')
            if d["fig"]:
                meta.append(f'{d["fig"]} 张图')
            tools = "".join(f"<code>{escape(t)}</code>" for t in c.get("tools", []))
            inner = (f'<b class="no">{num}</b><div class="tx"><h4>{escape(c["title"])}</h4><p>{markup.inline(c["lead"], pg)}</p>'
                     f'<div class="mt"><span>{" · ".join(meta)}</span>{tools}</div></div>')
            if c["ready"]:
                o.append(f'<a class="card" data-ch="{c["id"]}" href="{book.href(pg.ch, c["id"])}">{inner}</a>')
            else:
                o.append(f'<div class="card off">{inner}</div>')
        o.append("</div></section>")
    return "".join(o)


def _pnr(cmd: str):
    """Run an fpga/ make target that ends in pnrsum --json and return (summary, raw output)."""
    res = runner.run(cmd, "fpga", timeout=3600)
    try:
        return json.loads(res.out[res.out.index("{"):]), res.out
    except ValueError:
        return None, res.out


@gen("fmaxcores")
def fmaxcores(pg, pos, kw, cap):
    """The three cores through Yosys + nextpnr (make fmax), then real time = cycles / fmax for two workloads."""
    names = {"rv32_single": "单周期 <code>rv32_single</code>", "rv32_pipe": "五级流水 <code>rv32_pipe</code>",
             "rv32_core": "五级流水 + 陷入 <code>rv32_core</code>"}
    fmax, rows = {}, []
    for core, name in names.items():
        vals, u = [], None
        for seed in (1, 2, 3):              # place-and-route is noisy: three seeds, report the middle one
            s, out = _pnr(f"make -s fmax CORE={core} SEED={seed} PNRFLAGS=--json")
            if s is None:
                return pg.error(f"fmaxcores {core}：{out[-400:]}")
            vals.append(s["fmax"])
            u = u or s["util"]
        vals.sort()
        fmax[core] = vals[1]
        rows.append([name, f"{vals[1]:.1f} MHz", f"{vals[0]:.1f} – {vals[2]:.1f} MHz", f"{1000 / vals[1]:.1f} ns",
                     f"{u.get('TRELLIS_COMB', 0):,}", f"{u.get('TRELLIS_FF', 0):,}"])
    # the prose under this table says: pipelining raises the clock rate clearly; the trap logic costs little of it
    if not (fmax["rv32_pipe"] > 1.3 * fmax["rv32_single"] and fmax["rv32_core"] > 0.85 * fmax["rv32_pipe"]):
        return pg.error(f"fmaxcores：量出来的频率 {fmax} 和正文的说法对不上，请改正文")
    t1 = html_table(["处理器", "最高频率（中位数）", "三个种子的范围", "时钟周期", "LUT4", "触发器"], rows, align=".rrrrr")
    rows = []
    for label, cmd, pat in (("<code>sum</code>（3 条指令的循环）", "run-sum", r"共 (\d+) 个周期"),
                            ("官方测试 40 个", "riscv-tests SELFCHECK=1", r"（(\d+) 个周期）")):
        cyc = {}
        for core in ("rv32_single", "rv32_pipe"):
            r = runner.run(f"make -s {cmd}" + ("" if core == "rv32_single" else f" CORE={core}"), "cpu", timeout=1800)
            m = re.search(pat, r.out)
            if not m:
                return pg.error(f"fmaxcores：{cmd} {core}\n{r.out[-300:]}")
            cyc[core] = int(m.group(1))
        a, b = cyc["rv32_single"] / fmax["rv32_single"], cyc["rv32_pipe"] / fmax["rv32_pipe"]
        rows.append([label, f"{cyc['rv32_single']:,} 个周期 = {a:,.2f} µs", f"{cyc['rv32_pipe']:,} 个周期 = {b:,.2f} µs", f"{a / b:.2f} 倍"])
        # the prose says: the official tests run clearly faster on the pipeline, the three-instruction loop about the same
        lo, hi = (1.15, 9.0) if "官方" in label else (0.8, 1.15)
        if not lo < a / b < hi:
            return pg.error(f"fmaxcores：{label} 的速度比是 {a / b:.2f}，和正文的说法对不上，请改正文")
    t2 = html_table(["程序", "单周期", "五级流水", "流水线的速度是单周期的"], rows, align=".rrr")
    return t1 + t2


@gen("pnrseeds")
def pnrseeds(pg, pos, kw, cap):
    """Fmax of the SoC before / after the one-line change, for three placement seeds (six nextpnr runs)."""
    def where(path: dict) -> str:
        name = path["end"].replace("u_soc.u_core.", "").replace("u_soc.", "")
        what = {"C": "使能", "O": "使能", "L": "复位", "R": "复位"}.get(path["end_pin"][:1], path["end_pin"])
        if name.startswith("u_ram.mem"):       # the output register inside the block RAM is the old if_id.insn (figure c16_merge)
            return f"块 RAM 里的 if_id（{what}）"
        return f"{name}（{what}）"

    rows, gains, ends_after = [], [], []
    for seed in (1, 2, 3):
        cells, f = [f"种子 {seed}"], {}
        for precise in (1, 0):
            s, out = _pnr(f"make -s pnr SEED={seed} PRECISE={precise} PNRFLAGS=--json")
            if s is None:
                return pg.error(f"pnrseeds：{out[-400:]}")
            f[precise] = s["fmax"]
            cells += [f"{s['fmax']:.1f} MHz", escape(where(s["path"]))]
            if not precise:
                ends_after.append(where(s["path"]))
        gains.append(f[0] - f[1])
        cells.append(f"+{f[0] - f[1]:.1f} MHz" if f[0] >= f[1] else f"−{f[1] - f[0]:.1f} MHz")
        rows.append(cells)
    # the prose under this table says: faster with every seed, and the old end point (pc) is no longer the slowest
    if min(gains) <= 0 or any(e.startswith("pc") for e in ends_after):
        return pg.error(f"pnrseeds：提高 {gains}，改之后的终点 {ends_after}，和正文的说法对不上，请改正文")
    return html_table(["布局的随机种子", "改之前", "最慢路径的终点", "改之后", "最慢路径的终点", "提高"], rows, align=".r.r.r")


@gen("pnrpath")
def pnrpath(pg, pos, kw, cap):
    """The critical path of one place-and-route run, drawn to scale against the clock period."""
    s, out = _pnr(kw.get("cmd", "make -s pnr PRECISE=1") + " PNRFLAGS=--json")
    if s is None:
        return pg.error(f"pnrpath：{out[-400:]}")
    p = s["path"]
    period = 1000 / s["constraint"]
    budget = period / 2 if p["half"] else period
    W, x0, bar_y, bar_h = 800, 20, 62, 26
    scale = (W - 2 * x0) / max(budget, p["total"]) / 1.02
    kinds = {"clk-to-q": ("c-f2", "从时钟沿到数据出来（块 RAM）"), "logic": ("c-f1", "逻辑单元"), "routing": ("c-f3", "连线"), "setup": ("c-f4", "建立时间")}
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} 150" width="{W}" height="150" role="img" aria-label="关键路径">']
    lx = float(x0)
    used = [k for k in kinds if any(t == k and d > 0 for t, d in p["segs"])]
    for k in used:
        cls, name = kinds[k]
        total = sum(d for t, d in p["segs"] if t == k)
        label = f"{name} {total:.2f} ns"
        o.append(f'<rect class="{cls}" x="{lx:.1f}" y="14" width="12" height="12" rx="3"/><text class="c-leg" x="{lx + 17:.1f}" y="24">{escape(label)}</text>')
        lx += 17 + chart._tw(label) + 18
    x = float(x0)
    for t, d in p["segs"]:
        if d <= 0:
            continue
        w = d * scale
        o.append(f'<rect class="{kinds[t][0]}" x="{x:.1f}" y="{bar_y}" width="{max(w - 1.5, 0.8):.1f}" height="{bar_h}" tabindex="0" data-tip="{escape(kinds[t][1])}：{d:.2f} ns"/>')
        x += w
    o.append(f'<text class="c-lab" x="{x + 6:.1f}" y="{bar_y + bar_h / 2 + 4}" style="font-weight:650">{p["total"]:.2f} ns</text>')
    bx = x0 + budget * scale
    o.append(f'<line class="c-axis" x1="{bx:.1f}" y1="{bar_y - 12}" x2="{bx:.1f}" y2="{bar_y + bar_h + 12}" stroke-dasharray="4 3" style="stroke-width:1.6"/>')
    what = f"半个周期 {budget:.0f} ns" if p["half"] else f"一个周期 {budget:.0f} ns（{s['constraint']:.0f} MHz）"
    o.append(f'<text class="c-lab" x="{bx - 6:.1f}" y="{bar_y + bar_h + 28}" text-anchor="end">可用的时间：{escape(what)}　余量 {budget - p["total"]:.2f} ns</text>')
    o.append(f'<line class="c-axis" x1="{x0}" y1="{bar_y + bar_h + 6}" x2="{bx:.1f}" y2="{bar_y + bar_h + 6}"/>')
    o.append(f'<text class="c-tick" x="{x0}" y="{bar_y - 8}">{escape(p["start"])}</text>')
    o.append(f'<text class="c-tick" x="{x:.1f}" y="{bar_y - 8}" text-anchor="end">{escape(p["end"])}</text>')
    o.append("</svg>")
    return markup.figure(pg, "".join(o), cap, cls="chart", ident=kw.get("id", "pnrpath"), src="实测 · nextpnr 的时序报告", zoom=False)


C08 = "labs/c08_verify"
C08_BUGS = [("fifo_lap", "lap", "A", "满的判断只在读指针没绕圈时成立"),
            ("fifo_full32", "full32", "B", "满的判断写成了 32 位比较"),
            ("fifo_push", "push", "C", "满了还照样写"),
            ("fifo_elseif", "elseif", "D", "同拍读写时读指针不前进")]


@gen("fifohist")
def fifohist(pg, pos, kw, cap):
    """How full the 16-deep FIFO is over 2000 random cycles, for three knob settings (`+hist`)."""
    modes = [("默认旋钮", "写 50% · 读 75%", ""), ("写得多、读得少", "写 80% · 读 40%", "+push=80 +pop=40 "), ("旋钮也随机", "+mix：每 50 拍重抽", "+mix ")]
    data = []
    for _, _, plus in modes:
        res = runner.run(f'make -s test-random PLUS="{plus}+hist"', C08)
        levels = dict((int(a), int(b)) for a, b in re.findall(r"^L (\d+) (\d+)$", res.out, re.M))
        if len(levels) != 17 or res.rc:
            return pg.error(f"fifohist：{plus}\n{res.out[-400:]}")
        data.append([levels[i] for i in range(17)])
    top = max(max(d) for d in data)
    xs = [str(i) for i in range(17)]
    charts = [chart.col_chart(d, xs, title=name, note=sub, xlabel="队列里的数据个数", unit=" 拍", pw=178, h=236, vmax=top)
              for (name, sub, _), d in zip(modes, data)]
    rows = [[f"{i} 个" + ("（空）" if i == 0 else "（满）" if i == 16 else ""), *[str(d[i]) for d in data]] for i in range(17)]
    return chart_figure(pg, charts, cap, ["队列里有", *[f"{name}（{sub}）" for name, sub, _ in modes]], rows, ident="fifohist")


@gen("bugmatrix")
def bugmatrix(pg, pos, kw, cap):
    """Which method catches which of the four one-line bugs: every cell is a real run."""
    yes = lambda t: f'<span class="yes">✓</span> {t}'          # noqa: E731
    no = '<span class="no">✗</span> 漏掉'
    rows = []
    for stem, task, letter, what in C08_BUGS:
        dut = f"DUT=bugs/{stem}.sv"
        lint = runner.run(f"make -s lint {dut}", C08)
        directed = runner.run(f"make -s test-fifo {dut}", C08)
        rnd = runner.run(f"make -s test-random {dut}", C08)
        mix = runner.run(f'make -s test-random {dut} PLUS="+mix"', C08)
        fv = runner.run(f"make -s fv-{task}", C08)
        cells = [f"<b>{letter}</b>　{what}"]
        cells.append(yes("有警告") if lint.rc else no)
        cells.append(yes("报错") if directed.rc else no)
        for res in (rnd, mix):
            m = re.search(r"FAIL  (\d+)", res.out)
            cells.append(yes(f"{(int(m.group(1)) - 25000) // 10000 + 1} 拍后") if res.rc and m else no)
        m = re.search(r"failed assertion \S+?(\w+) at .* step (\d+)", fv.out)
        if fv.rc == 0 or not m:
            return pg.error(f"bugmatrix：fv-{task} 没有找到反例\n{fv.out[-500:]}")
        cells.append(yes(f"第 {m.group(2)} 步，<code>{m.group(1)}</code>"))
        rows.append(cells)
    return html_table(["改了一处的 FIFO", "lint", "定向测试", "随机 · 默认旋钮", "随机 · <code>+mix</code>", "形式验证"], rows)


@gen("ramice40")
def ramice40(pg, pos, kw, cap):
    """The same 256 × 8 RAM with asynchronous and synchronous read, mapped to iCE40."""
    rows = []
    for sync, name in ((0, "异步读：<code>assign rdata = mem[raddr];</code>"), (1, "同步读：<code>rdata &lt;= mem[raddr];</code>")):
        res = runner.run(f"make -s ice40-ram SYNC={sync}", "labs/c07_mem")
        cells = dict((k, int(v)) for v, k in re.findall(r"(\d+)\s+(SB_\w+|cells)", res.out))
        ffs = sum(v for k, v in cells.items() if k.startswith("SB_DFF"))
        rows.append([name, str(cells.get("SB_LUT4", 0)), str(ffs), str(cells.get("SB_RAM40_4K", 0)), str(cells.get("cells", 0))])
    return html_table(["256 × 8 的 <code>ram</code>", "查找表", "触发器", "块 RAM", "单元总数"], rows, align=".rrrr")


@gen("seqfsm")
def seqfsm(pg, pos, kw, cap):
    """Transition table of seq101, read off a simulation that visits every (state, input) pair."""
    res = runner.run("make -s seqtable", "labs/c06_fsm")
    table: dict = {}
    for src, bit, dst, hit in re.findall(r"T (\w+) ([01]) (\w+) ([01])", res.out):
        table.setdefault(src, {})[bit] = [dst, hit]
        table.setdefault(dst, {})["hit"] = hit
    if len(table) != 4 or any(set(v) != {"0", "1", "hit"} for v in table.values()):
        return pg.error(f"seqfsm：转移表不完整 {table}\n{res.out[-300:]}")
    return data_block("data-seqfsm", table)


@gen("counterfmax")
def counterfmax(pg, pos, kw, cap):
    """Fmax and logic cells of the W-bit counter on iCE40 HX8K, from nextpnr (`make fmax-counter W=…`)."""
    widths = [4, 8, 16, 32, 64]
    fmax, lcs = {}, {}
    for wd in widths:
        res = runner.run(f"make -s fmax-counter W={wd}", "labs/c05_ff")
        f = re.findall(r"Max frequency[^:]*: ([\d.]+) MHz", res.out)
        c = re.search(r"ICESTORM_LC:\s+(\d+)/", res.out)
        if not f or not c:
            return pg.error(f"counterfmax：W={wd}\n{res.out[-400:]}")
        fmax[wd], lcs[wd] = float(f[-1]), int(c.group(1))
    xs = [str(wd) for wd in widths]
    c1 = chart.line_chart([("最高时钟频率", [fmax[wd] for wd in widths])], xs, title="计数器越宽，能跑的时钟越慢", xlabel="计数器位宽 W", unit=" MHz", pw=300)
    rows = [[f"{wd} 位", f"{fmax[wd]:.1f} MHz", f"{1000 / fmax[wd]:.2f} ns", str(lcs[wd])] for wd in widths]
    fig = markup.figure(pg, c1, cap, cls="chart", ident="counterfmax", src="nextpnr-ice40 实测", zoom=False)
    return fig + html_table(["位宽", "最高频率", "对应的最短周期", "占用逻辑单元"], rows, align=".rrr")


@gen("alustats")
def alustats(pg, pos, kw, cap):
    g = cell_counts("labs/c04_arith", "alu_pkg.sv alu.sv", "alu", "synth")
    l = cell_counts("labs/c04_arith", "alu_pkg.sv alu.sv", "alu", "synth_ice40")
    rows = [["通用门（<code>synth</code>）", str(g["cells"]),
             "、".join(f"{v} 个 <code>{escape(k)}</code>" for k, v in sorted(g.items(), key=lambda kv: -kv[1])[1:5]) + " …"],
            ["iCE40 FPGA（<code>synth_ice40</code>）", str(l["cells"]),
             "、".join(f"{v} 个 <code>{escape(k)}</code>" for k, v in sorted(l.items(), key=lambda kv: -kv[1]) if k != "cells")]]
    return html_table(["综合目标", "单元总数", "其中"], rows, align=".r.")


@gen("seg7")
def seg7(pg, pos, kw, cap):
    res = runner.run("make -s seg7table", "labs/c03_comb")
    table = dict(re.findall(r"S (\w) ([01]{7})", res.out))
    if len(table) != 16:
        return pg.error(f"seg7：只得到 {len(table)} 行\n{res.out[-400:]}")
    return data_block("data-seg7", table)


@gen("table4")
def table4(pg, pos, kw, cap):
    """Four-state operator table, exhaustively simulated by Icarus (labs/c02_bits/tb_table4.sv)."""
    res = runner.run("make -s table4", "labs/c02_bits")
    rows = {}
    for line in res.out.split("\n"):
        m = re.match(r"T (\S) (\S) (\S) \| (.+)$", line)
        if m:
            rows[m.group(1) + m.group(2) + m.group(3)] = m.group(4).split()
    if len(rows) != 64:
        return pg.error(f"table4：只得到 {len(rows)} 行\n{res.out[-600:]}")
    return data_block("data-table4", rows)


import gens_asic  # noqa: E402,F401  第 17 – 20 章的生成器（标准单元、工艺角、综合到 sky130、静态时序分析、同步器的 MTBF）

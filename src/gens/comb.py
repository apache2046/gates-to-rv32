"""“选择与译码”一章的生成器：几种写法的对比表、N 选一的曲线、七段译码表。数字全部来自 labs/comb/measure.py 的输出。"""
import re

import chart
from genlib import GenError, chart_figure, code, data_block, gen, need, run, table

LAB = "labs/comb"
NAME = {"case": "并排的 <code>case</code>", "if": "<code>if</code> / <code>else if</code>", "tree": "两层二选一", "index": "用 <code>sel</code> 当下标"}
FILE = {"case": "mux4.sv", "if": "alt/mux4_if.sv", "tree": "alt/mux4_tree.sv", "index": "alt/mux4_idx.sv"}


def _bound(kw, out):
    """正文引用的数字写在 must= 里，和输出对不上就报错。"""
    for pat in kw.get("must", "").split(";;"):
        if pat and not re.search(pat, out, re.M):
            raise GenError(f"输出里没有 must= 要求的 {pat!r}\n{out}")


@gen("comb_mux4")
def mux4(pg, pos, kw, cap):
    out = run("make -s cmp-mux4", LAB).out
    _bound(kw, out)
    rows = []
    for k in ("case", "if", "tree", "index"):
        g = need(out, rf"^\s*{k}\s+门\s+(\d+)", int)
        d = need(out, rf"^\s*{k}\s+门\s+\d+\s+级\s+(\d+)", int)
        lut = need(out, rf"^\s*{k}\s.*LUT\s+(\d+)\s+LUT 级", int)
        rows.append([NAME[k], code(FILE[k]), str(g), str(d), str(lut)])
    return table(["写法", "文件", "门", "最多穿过几级门", "iCE40 的 LUT"], rows, align="..rrr")


@gen("comb_muxn")
def muxn(pg, pos, kw, cap):
    out = run("make -s cmp-muxn", LAB).out
    _bound(kw, out)
    sizes, kinds = (4, 8, 16, 32), (("if", "if 链"), ("case", "case"), ("index", "下标"))
    get = lambda n, k, rx: need(out, rf"^\s*N={n} {k}\s.*?{rx}\s+(\d+)", int)                 # noqa: E731
    gate = {(n, k): get(n, k, "门") for n in sizes for k, _ in kinds}
    lev = {(n, k): get(n, k, "级") for n in sizes for k, _ in kinds}
    lut = {(n, k): get(n, k, "LUT") for n in sizes for k, _ in kinds}
    fl = {(n, k): get(n, k, "LUT 级") for n in sizes for k, _ in kinds}
    xs = [str(n) for n in sizes]
    c1 = chart.line_chart([(name, [lev[n, k] for n in sizes]) for k, name in kinds], xs, title="综合成门：最多穿过几级", xlabel="几选一", unit=" 级", pw=220)
    c2 = chart.line_chart([(name, [fl[n, k] for n in sizes]) for k, name in kinds], xs, title="放进 iCE40：最多穿过几个 LUT", xlabel="几选一", unit=" 级", pw=220)
    rows = [[f"{n} 选一，{name}", str(gate[n, k]), str(lev[n, k]), str(lut[n, k]), str(fl[n, k])] for n in sizes for k, name in kinds]
    return chart_figure(pg, [c1, c2], cap, ["写法（每路 8 位）", "门", "级", "LUT", "LUT 级"], rows, ident="comb_muxn")


@gen("comb_ohmux")
def ohmux(pg, pos, kw, cap):
    out = run("make -s cmp-ohmux", LAB).out
    _bound(kw, out)
    rows = []
    for k, name, f in (("case", "<code>case (1'b1)</code>，排着队", "alt/ohmux_case.sv"), ("unique-case", "<code>unique case (1'b1)</code>，保证只有一条成立", "alt/ohmux_uniq.sv"),
                       ("and-or", "逐路放行，再“或”到一起", "ohmux.sv")):
        g = need(out, rf"^\s*{k}\s+门\s+(\d+)", int)
        d = need(out, rf"^\s*{k}\s+门\s+\d+\s+级\s+(\d+)", int)
        lut = need(out, rf"^\s*{k}\s.*LUT\s+(\d+)\s+LUT 级", int)
        rows.append([name, code(f), str(g), str(d), str(lut)])
    return table(["写法", "文件", "门", "级", "iCE40 的 LUT"], rows, align="..rrr")


@gen("comb_latchtools")
def latchtools(pg, pos, kw, cap):
    """少写一个分支：always @* 和 always_comb 两种写法，Verilator 和 Yosys 各说了什么。每一格都从输出里读。"""
    lint_row, syn_row = [], []
    for f in ("bugs/opsel_latch.sv", "bugs/opsel_latch_comb.sv"):
        names = list(dict.fromkeys(re.findall(r"^%Warning-([A-Z]+):", run(f"make -s lint-opsel DUT={f}", LAB, ok=None).out, re.M)))
        lint_row.append("警告 " + "、".join(code(n) for n in names) if names else "没有警告")
        out = run(f"make -s synth-opsel DUT={f}", LAB, ok=None).out
        if "ERROR: Latch inferred" in out:
            syn_row.append("报错，停下")
        elif "Warning: Latch inferred" in out:
            syn_row.append(f"警告，继续做，电路里多出 {need(out, r'^ +([0-9]+) +[$]_DLATCH_', int)} 个锁存器")
        else:
            raise GenError(f"Yosys 没有提到锁存器：{f}\n{out[-800:]}")
    if syn_row[0] == syn_row[1]:
        raise GenError("两种写法在 Yosys 里反应一样了，正文“主要就是为了这个”要改")
    return table(["同一个错误", "写成 <code>always @*</code>", "写成 <code>always_comb</code>"], [["Verilator", *lint_row], ["Yosys", *syn_row]])


@gen("comb_seg7")
def seg7(pg, pos, kw, cap):
    """参考答案的译码表，嵌进页面给数码管部件用。"""
    out = run("make -s seg7table", LAB, deps=["labs/comb/sol/hex7seg.sv"]).out
    tab = dict(re.findall(r"^S ([0-9a-f]) ([01]{7})$", out, re.M))
    if len(tab) != 16:
        raise GenError(f"译码表只读到 {len(tab)} 行\n{out}")
    return data_block("data-seg7", tab)

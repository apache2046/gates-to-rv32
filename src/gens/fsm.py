"""状态机那一章（fsm）的生成器：部件用的转移表、检查表、三种写法的面积、编码对比图。数字全部来自运行。"""
import re

import chart
from genlib import chart_figure, code, data_block, gen, need, run, table

LAB = "labs/fsm"
FIGS = {"seq101": {"fig": "fsm_seq101", "start": "IDLE", "inputs": [["0", "din = 0"], ["1", "din = 1"]], "in": "din", "out": "hit"},
        "vending": {"fig": "fsm_vending", "start": "S0", "inputs": [["0", "不投币"], ["5", "投 5 角"], ["10", "投 1 元"]], "in": "投币", "out": "vend change"}}


def _table(name: str) -> dict:
    """make table-NAME 的每一行：T 状态 输入 下一个状态 输出…  → {状态: {输入: 下一个}}，以及到达每个状态之后的输出"""
    res = run(f"make -s table-{name}", LAB)
    nxt, bits = {}, {}
    for src, key, dst, out in re.findall(r"^T (\w+) (\d+) (\w+) ([01 ]+)$", res.out, re.M):
        nxt.setdefault(src, {})[key] = dst
        if bits.setdefault(dst, out.strip()) != out.strip():
            raise RuntimeError(f"{name}：走到 {dst} 之后的输出不止一种，它不是 Moore 型")
    want = {k for k, _ in FIGS[name]["inputs"]}
    if set(bits) != set(nxt) or any(set(v) != want for v in nxt.values()):
        raise RuntimeError(f"{name} 的转移表不完整：{nxt} / {bits}")
    return {"next": nxt, "bits": bits}


@gen("fsm_table")
def fsm_table(pg, pos, kw, cap):
    """@gen fsm_table seq101  →  给部件 fsmplay 用的数据"""
    return data_block(f"fsm-{pos[0]}", {**FIGS[pos[0]], **_table(pos[0])})


@gen("fsm_vendgrid")
def fsm_vendgrid(pg, pos, kw, cap):
    """售货机的“状态 × 输入”检查表，从仿真里读回来。"""
    t = _table("vending")
    mean = {"S0": "欠 0 角", "S5": "欠 5 角", "S10": "欠 10 角", "S15": "正在出货", "S20": "正在出货、找零"}
    rows = []
    for s in ("S0", "S5", "S10", "S15", "S20"):
        n = t["next"][s]
        cells = [code(n["0"]), code(n["5"]), code(n["10"])]
        if s in ("S15", "S20"):
            cells = [cells[0]] + [f'<mark style="font:650 13px var(--mono);padding:3px 9px;border-radius:5px">{n[k]}</mark>' for k in ("5", "10")]
        rows.append([f"{code(s)}　{mean[s]}", *cells])
    return table(["站在哪个状态", "没有投币", "投 5 角", "投 1 元"], rows, ".ccc")


@gen("fsm_stylecmp")
def fsm_stylecmp(pg, pos, kw, cap):
    """同一台售货机的三种写法：Yosys 按默认做法、和不许重新编码时，各用多少单元"""
    files = [("两段式", "vending.sv", ""), ("一段式", "alt/vending_one.sv", " DUT=alt/vending_one.sv"), ("三段式", "alt/vending_three.sv", " DUT=alt/vending_three.sv")]
    rows, got = [], {}
    for name, f, dut in files:
        cells = []
        for enc in ("", " ENC=none"):
            r = run(f"make -s fsm-vending{dut}{enc}", LAB)
            got[name, enc] = need(r, r"整个模块 (\d+) 个单元", int), need(r, r"触发器 (\d+) 个", int)
            cells.append("{} 个，其中触发器 {} 个".format(*got[name, enc]))
        rows.append([f"{name}（{code(f)}）", *cells])
    a, b = "", " ENC=none"
    # 正文说：默认做法下三段式最大（是两段式的两倍以上）；不许重新编码时，三段式反而最小
    if not (got["三段式", a][0] > 2 * got["两段式", a][0] and got["三段式", b][0] < min(got["一段式", b][0], got["两段式", b][0])):
        raise RuntimeError(f"和正文的说法对不上：{got}")
    return table(["写法", "Yosys 默认（自己改成独热）", "要求它别动编码（<code>ENC=none</code>）"], rows)


@gen("fsm_encoding")
def fsm_encoding(pg, pos, kw, cap):
    res = run("make -s encodings", LAB)
    data = {}
    for n, kind, bits, lut, mhz in re.findall(r"^\s*(\d+)\s+(二进制|Gray|独热)\s+(\d+)\s+(\d+)\s+(\d+) MHz", res.out, re.M):
        data[kind, int(n)] = int(bits), int(lut), int(mhz)
    sizes = sorted({n for _, n in data})
    kinds = ["二进制", "Gray", "独热"]
    if len(data) != 15:
        raise RuntimeError(f"encodings 只读到 {len(data)} 行\n{res.out[-500:]}")
    # 正文说：独热的频率在每个规模上都明显更高（1.4 倍以上），Gray 和二进制差不多，64 个状态时独热的查找表更少
    for n in sizes:
        b, g, o = (data[k, n][2] for k in kinds)
        if not (o > 1.4 * b and abs(g - b) < 0.15 * b):
            raise RuntimeError(f"和正文的说法对不上：{n} 个状态 {b} / {g} / {o} MHz")
    if not data["独热", 64][1] < 0.8 * data["二进制", 64][1]:
        raise RuntimeError("64 个状态时独热的查找表没有明显更少")
    xs = [str(n) for n in sizes]
    c1 = chart.line_chart([(k, [data[k, n][2] for n in sizes]) for k in kinds], xs, title="最高时钟频率", xlabel="状态个数", unit=" MHz", pw=190)
    c2 = chart.line_chart([(k, [data[k, n][1] for n in sizes]) for k in kinds], xs, title="查找表个数", xlabel="状态个数", unit=" 个", pw=190)
    rows = [[f"{n} 个状态，{k}", str(data[k, n][0]), str(data[k, n][1]), f"{data[k, n][2]} MHz"] for n in sizes for k in kinds]
    return chart_figure(pg, [c1, c2], cap, ["状态机", "状态寄存器（位）", "查找表", "最高频率"], rows, ident="fsm_encoding", src="nextpnr-ice40 实测")

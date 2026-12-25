"""第 compose 章的生成器：改造每一步的账、语法支持表、灯数和电路大小、lint 警告速查。数字和文字全部来自 labs/compose 里的命令。"""
import json
import re
from pathlib import Path

import chart
from genlib import chart_figure, code, gen, need, run, table

LAB = "labs/compose"
ROOT = Path(__file__).resolve().parents[2]


@gen("compose_steps")
def compose_steps(pg, pos, kw, cap):
    """改造的每一步量一遍（make steps）。"""
    out = run("make -s steps", LAB).out
    rows = re.findall(r"^\s*(\d) (\S+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)$", out, re.M)
    if len(rows) != 5:
        raise RuntimeError(out[-600:])
    line, longest, warn, ff = ([int(r[k]) for r in rows] for k in (3, 4, 5, 7))
    facts = {"第一版 188 行": line[0] == 188, "多了近四成": 1.35 < line[4] / line[0] < 1.4, "两百多行降到 69 行": longest[1] > 200 and longest[4] == 69,
             "第三步的顶层一百来行": 95 < longest[3] < 125, "少 13 个触发器": ff[0] - ff[1] == 13 and len(set(ff[1:])) == 1, "8 条警告": warn == [8, 0, 0, 0, 0]}
    if not all(facts.values()):
        raise RuntimeError(f"正文里的数字和 make steps 对不上：{[k for k, v in facts.items() if not v]}\n{out}")
    names = {"0": "第一版", "1": "起名字：包、enum、按名字接线", "2": "捆成结构体", "3": "一盏灯一个模块，generate 复制", "4": "其余的也拆成小模块"}
    # 列：步 名 文件 代码行 最长模块 警告 改几行 触发器 单元
    body = [[f"{r[0]}", names[r[0]], r[2], r[3], r[4], f'<b style="color:var(--hot)">{r[5]}</b>' if r[5] != "0" else "0", r[6], r[7], r[8]] for r in rows]
    return table(["", "做了什么", "文件", "代码行", "最长的模块", "lint 警告", "加两盏灯改几行", "触发器", "单元"], body, "r.rrrrrrr")


WAY = [  # 特性 id，页面上怎么说，没有的时候怎么写
    ("d_package", "包，用 `包名::名字` 引用", ""),
    ("d_import", "`import 包名::*`", "写全 `包名::名字`"),
    ("d_struct_packed", "`struct packed`，当信号、端口、寄存器用", ""),
    ("ARRAY", "结构体的数组：`cmd_t [3:0] q`，再取 `q[i]`", "二维向量，取出来放进一个结构体变量再用"),
    ("d_struct_local", "在 `always_comb` 里面声明结构体变量", "搬到模块一级声明"),
    ("d_assign_pattern", "`'{…}` 按名字或按次序赋值", "用拼接 `{…}`，次序和声明一致"),
    ("d_union_packed", "`union packed`：同一串位的两种看法", ""),
    ("d_struct_unpacked", "不带 `packed` 的结构体", "加上 `packed`"),
    ("d_const_func", "展开时求值的函数", ""),
    ("d_generate", "`generate` 的 for、if、case", ""),
    ("d_param_type", "`parameter type T`", "传位宽 `parameter int W`"),
    ("d_array_query", "`$bits(类型)`", "`$bits(变量)`，或者自己算一个常数"),
    ("d_interface", "`interface` 和 `modport`", "分开的端口，数据那一根用结构体"),
    ("d_interface_logic", "`interface` 里面写逻辑", "写成模块"),
    ("d_iface_array", "`interface` 的数组", "分开的端口，写成向量"),
    ("d_stream_op", "流操作符 `{<<8{x}}`", "拼接，或者一个 for 循环"),
]
SHOW = {"ok": '<span style="color:var(--mem)">✓</span>', "WRONG": '<b style="color:var(--hot)">读错</b>', "reject": "报错", "crash": "报错"}


def tick(s: str) -> str:
    return re.sub(r"`([^`]+)`", lambda m: code(m.group(1)), s)


@gen("compose_feat")
def compose_feat(pg, pos, kw, cap):
    """把设计写大要用的写法，四件工具各认到哪一步。取自 labs/sv_features/matrix.json；结构体的数组由这一章的实验测。"""
    data = json.loads((ROOT / "labs/sv_features/matrix.json").read_text(encoding="utf-8"))
    res = {f["id"]: {k: v["status"] for k, v in f["results"].items()} for f in data["features"]}
    alt = "DUT=alt/panel_cfgarray.sv"
    need(run(f"make -s sim-panel {alt}", LAB), r"(PASS  panel)", None)
    need(run(f"make -s vsim-panel {alt}", LAB), r"(PASS  panel)", None)
    need(run(f"make -s gate-panel {alt}", LAB, ok=None), r"(FAIL  panel)", None)
    need(run(f"make -s gate-panel {alt} READER=slang", LAB), r"(PASS  panel)", None)
    res["ARRAY"] = {"iverilog": "ok", "verilator": "ok", "yosys": "WRONG", "yosys_slang": "ok"}
    rows = []
    for fid, say, other in WAY:
        r = res[fid]
        cells = []
        for t in ("iverilog", "verilator", "yosys", "yosys_slang"):
            st = r[t] if r[t] in SHOW else r[t].upper() if r[t].upper() in SHOW else r[t].lower()
            if st not in SHOW:
                raise RuntimeError(f"{fid} / {t}：不认识的结果 {r[t]!r}")
            cells.append(SHOW[st])
        rows.append([tick(say), *cells, tick(other)])
    return table(["写法", "Icarus", "Verilator", "Yosys 自带", "Yosys + slang", "不能用的时候"], rows, ".cccc.")


@gen("compose_size")
def compose_size(pg, pos, kw, cap):
    """灯数和电路大小：每多一盏灯，多同样大的一份。"""
    out = run("make -s size", LAB).out
    got = [(int(n), int(c), int(f)) for n, c, f in re.findall(r"^N_LAMP = (\d+)：(\d+) 个单元，其中 (\d+) 个触发器$", out, re.M)]
    if [g[0] for g in got] != [1, 2, 4, 8, 16]:
        raise RuntimeError(out[-400:])
    per = {(b[2] - a[2]) / (b[0] - a[0]) for a, b in zip(got, got[1:])}
    if per != {36}:
        raise RuntimeError(f"图注说每盏灯 36 个触发器，实测 {per}")
    c = chart.hbar_chart([(f"N_LAMP = {n}", c) for n, c, _ in got], title="同一份代码，综合出来多少个单元", unit=" 个", w=560)
    rows = [[str(n), str(c), str(f)] for n, c, f in got]
    return chart_figure(pg, [c], cap, ["N_LAMP", "单元", "其中触发器"], rows, ident="size", align="rrr", src="make size 实测")


KINDS = [  # 警告，示例里取哪一行，它在说什么，多半怎么办
    ("WIDTHTRUNC", r"assign y = a;", "右边比左边宽，高位会丢", "真的不要高位，就写出来：`a[3:0]` 或 `4'(a)`"),
    ("WIDTHEXPAND", r"assign y = n;", "右边比左边窄，前面补 0", "想清楚补 0 对不对，写成 `8'(n)`"),
    ("SELRANGE", r"assign y = a\[8\];", "下标超出了范围", "错误，改"),
    ("UNUSEDSIGNAL", r"assign y = a\[0\];", "有几位没有人用", "先怀疑接错了、漏写了；真的不用再放行"),
    ("UNDRIVEN", r"assign y\[0\]", "有几位没有人驱动", "几乎总是错误"),
    ("PINMISSING", r"is_nine u_cmp", "例化时有端口没接", "接上。真的不要，就接到一根名字带 `unused` 的线上"),
    ("IMPLICIT", r"assign carry", "用了没有声明的名字，工具替你造了一根 1 位的线", "多半是拼错了名字"),
    ("LATCH", r"always_comb if", "组合逻辑里有一条路没有赋值", "开头给默认值"),
    ("BLKSEQ", r"q = d;", "时钟沿上用了 `=`", "换成 `<=`"),
    ("MULTIDRIVEN", r"if \(a\) q <=", "两个块给同一个信号赋值", "合成一个块"),
    ("UNOPTFLAT", r"y\[2:0\], y\[3\]", "组合逻辑绕了一圈回到自己", "真的有环，就拆开；也可能只是同一个向量的不同位首尾相接"),
    ("UNSIGNED", r"n < 4'", "这个比较永远是同一个结果", "看看参数取到边界时位宽够不够"),
    ("CMPCONST", r"n > 4'd15", "同上", "同上"),
    ("ASCRANGE", r"clog2\(N\)-1", "向量的范围写反了，比如 `[-1:0]`", "多半是参数取了 1，见[[compose#edge]]"),
    ("REALCVT", r"localparam int DIV", "小数变成了整数", "自己写清楚取整的办法"),
    ("GENUNNAMED", r"for \(genvar", "生成块没有名字", "写 `begin : g_…`"),
    ("VARHIDDEN", r"logic \[3:0\] n;", "里层的名字盖住了外层的", "换一个名字"),
    ("UNUSEDPARAM", r"parameter int W", "参数没有人用", "删掉，或者查一查哪里写死了数字"),
]


@gen("compose_warn")
def compose_warn(pg, pos, kw, cap):
    """18 种常见的 lint 警告：每种都真的触发一次（make warn），例子取自 lint/warn.sv。"""
    out = run("make -s warn", LAB).out
    said = re.findall(r"^([A-Z]+)\s+\S", out, re.M)
    src = (ROOT / LAB / "lint/warn.sv").read_text(encoding="utf-8")
    rows = []
    for name, pat, say, do in KINDS:
        if name not in said:
            raise RuntimeError(f"make warn 没有触发 {name}")
        body = src[src.index(f"module w_{name.lower()} "):]
        line = next(t.strip() for t in body.split("\n") if re.search(pat, t))
        line = re.sub(r"^module .*?#\((.*?)\).*$", r"#(\1)", line)
        rows.append([code(name), code(line), tick(say), link(tick(do))])
    missing = set(said) - {k[0] for k in KINDS} - {"PASS"}
    if missing:
        raise RuntimeError(f"表里漏了 {missing}")
    return table(["警告", "会触发它的一行", "它在说什么", "多半怎么办"], rows, "....")


def link(s: str) -> str:
    return s.replace("[[compose#edge]]", '<a href="#edge">参数的边界</a>')

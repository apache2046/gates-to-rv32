"""“加法器一家”一章的生成器：成绩单、几张数据图、几张小表。数字全部来自 labs/adders 里的 make score-…、make trees、make chains。"""
import re

import chart
from genlib import GenError, chart_figure, code, gen, need, run, table

LAB = "labs/adders"
SOL = ["labs/adders/sol/brentkung.sv"]                  # Brent-Kung 是练习，量的时候用参考答案
NAME = {"ripple": "行波进位", "cskip": "跳过进位", "csel": "选择进位", "cla": "超前进位", "sklansky": "Sklansky", "koggestone": "Kogge-Stone",
        "brentkung": "Brent-Kung", "plus": "直接写 <code>+</code>"}
PLAIN = {**NAME, "plus": "直接写 +"}


def _bound(kw, out):
    """正文引用的数字写在 must= 里，和输出对不上就报错。"""
    for pat in kw.get("must", "").split(";;"):
        if pat and not re.search(pat, out, re.M):
            raise GenError(f"输出里没有 must= 要求的 {pat!r}\n{out}")


def _score(what):
    return run(f"make -s score-{what}", LAB, deps=SOL).out


def _get(out, n, k, rx, cast=int):
    return need(out, rf"^\s*N={n}\s+{k}\s.*?{rx}", cast)


@gen("adders_chains")
def chains(pg, pos, kw, cap):
    """一万对随机数各要几级，画到最坏的 32 级为止，好看出中间空着多少。"""
    out = run("make -s chains", LAB).out
    _bound(kw, out)
    hist = {int(a): int(b) for a, b in re.findall(r"^\s*(\d+) 级\s+(\d+) 组", out, re.M)}
    if sum(hist.values()) != 10000:
        raise GenError(f"分布加起来不是一万组\n{out}")
    xs = list(range(1, 33))
    c = chart.col_chart([hist.get(x, 0) for x in xs], [str(x) for x in xs], title="一万对 32 位随机数，各要过几级全加器才全部定下来", xlabel="级", unit=" 组", pw=700, h=240)
    empty = iter([hist.get(x, 0) == 0 for x in xs])                       # col_chart 给 0 也留一小截；这里要让人看出“一次也没有”，拿掉
    c = re.sub(r'<path class="c-f1" [^>]*/>', lambda m: "" if next(empty) else m[0], c)
    return chart_figure(pg, [c], cap, ["几级", "组数"], [[str(x), str(hist[x])] for x in sorted(hist)], ident="adders_chains")


@gen("adders_trees")
def tree_table(pg, pos, kw, cap):
    out = run("make -s trees", LAB, deps=SOL).out
    _bound(kw, out)
    rows = []
    for zh, k in (("行波（一条链）", "行波"), ("Sklansky", "Sklansky"), ("Kogge-Stone", "Kogge-Stone"), ("Brent-Kung", "Brent-Kung")):
        row = [zh]
        for n in (16, 64):
            row += [need(out, rf"^\s*{n} 位\s+{k}\s.*?{f}\s+(\d+)", None) for f in ("层", "节点", "扇出", "横线")]
        rows.append(row)
    head = ["", "16 位：层", "节点", "扇出", "横线", "64 位：层", "节点", "扇出", "横线"]
    return table(head, rows, align=".rrrrrrrr")


@gen("adders_score")
def score(pg, pos, kw, cap):
    lev, sky, ice = _score("levels"), _score("sky130"), _score("ice40")
    _bound(kw, lev + sky + ice)
    rows = []
    for k, zh in NAME.items():
        star = "*" if k == "cskip" else ""
        depth, d_sky, d_ice = _get(lev, 32, k, r"级 +(\d+)"), _get(sky, 32, k, r"延迟 +([\d.]+)", float), _get(ice, 32, k, r"延迟 +([\d.]+)", float)
        rows.append([zh, f"{depth}{star}", str(_get(lev, 32, k, r"门 +(\d+)")), f"{d_sky:.2f}{star}", str(_get(sky, 32, k, r"面积 +(\d+)")),
                     f"{d_ice:.1f}", str(_get(ice, 32, k, r"LUT +(\d+)"))])
    return table(["32 位", "级", "门", "sky130<br>延迟 ns", "sky130<br>面积 µm²", "iCE40<br>延迟 ns", "iCE40<br>LUT"], rows, align=".rrrrrr")


@gen("adders_levels")
def levels(pg, pos, kw, cap):
    out = _score("levels")
    _bound(kw, out)
    ns, show = (8, 16, 32, 64), ("ripple", "csel", "plus", "koggestone")
    xs = [str(n) for n in ns]
    c1 = chart.line_chart([(PLAIN[k], [_get(out, n, k, r"级 +(\d+)") for n in ns]) for k in show], xs, title="最多穿过几级门", xlabel="位宽", unit=" 级", pw=170)
    c2 = chart.line_chart([(PLAIN[k], [_get(out, n, k, r"门 +(\d+)") for n in ns]) for k in show], xs, title="一共几个门", xlabel="位宽", unit=" 个", pw=170)
    rows = [[NAME[k]] + [str(_get(out, n, k, r"级 +(\d+)")) for n in ns] + [str(_get(out, n, k, r"门 +(\d+)")) for n in ns] for k in NAME]
    head = ["加法器"] + [f"{n} 位：级" for n in ns] + [f"{n} 位：门" for n in ns]
    return chart_figure(pg, [c1, c2], cap, head, rows, ident="adders_levels")


@gen("adders_scatter")
def scatter(pg, pos, kw, cap):
    out = _score("sky130")
    _bound(kw, out)
    pts, rows = [], []
    for k in NAME:
        d, a = _get(out, 64, k, r"延迟 +([\d.]+)", float), _get(out, 64, k, r"面积 +(\d+)")
        rows.append([NAME[k], f"{d:.2f}", str(a)])
        if k not in ("ripple", "cskip", "brentkung"):                     # 行波太远，跳过进位含假路径，Brent-Kung 和 + 是同一个点
            pts.append(("直接写 +，也就是 Brent-Kung" if k == "plus" else PLAIN[k], a, d * 1000, 0))
    c = chart.scatter(pts, ["64 位"], title="64 位加法器放进 sky130：越靠左下越好", xlabel="面积（µm²）", ylabel="延迟（ps）", w=720, h=340)
    # Sklansky 和超前进位靠得很近：把 Sklansky 的名字挪到点的左边
    c, n = re.subn(r'x="([\d.]+)" y="([\d.]+)" text-anchor="start">Sklansky<', lambda m: f'x="{float(m[1]) - 20:.1f}" y="{m[2]}" text-anchor="end">Sklansky<', c)
    if n != 1:
        raise GenError("散点图里没有找到 Sklansky 的名字，看看还要不要挪")
    return chart_figure(pg, [c], cap, ["64 位", "延迟 ns", "面积 µm²"], rows, ident="adders_scatter")


@gen("adders_default")
def default(pg, pos, kw, cap):
    out = _score("default")
    _bound(kw, out)
    rows = []
    for k in kw.get("only", " ".join(NAME)).split():
        ns = _get(out, 32, k, r"延迟 +([\d.]+)", float)
        rows.append([NAME[k], f"{ns:.2f}", str(_get(out, 32, k, r"面积 +(\d+)"))])
    return table(["32 位，默认脚本", "延迟 ns", "面积 µm²"], rows, align=".rr")


@gen("adders_plusmap")
def plusmap(pg, pos, kw, cap):
    out = _score("plusmap")
    _bound(kw, out)
    rows = []
    for k, zh in (("默认", "默认（就是 Brent-Kung）"), ("sklansky", code("choices/sklansky.v")), ("kogge-stone", code("choices/kogge-stone.v")), ("han-carlson", code("choices/han-carlson.v"))):
        rows.append([zh] + [need(out, rf"^\s*{k}\s.*?{f}\s+([\d.]+)", None) for f in ("级", "门", "延迟", "面积")])
    return table(["同一行 <code>a + b + cin</code>，32 位", "级", "门", "sky130 延迟 ns", "面积 µm²"], rows, align=".rrrr")


@gen("adders_special")
def special(pg, pos, kw, cap):
    out = _score("special")
    _bound(kw, out)
    say = {"a + b": "每一位的和都要", "a < b": "只要最后一个进位", "a + 1": "<code>b</code> 是常数，除了第 0 位，没有哪一位会“产生”", "a == b": "连进位都不要"}
    rows = [[code(k), say[k]] + [need(out, rf"^\s*{re.escape(k)}\s.*?{f}\s+(\d+)", None) for f in ("级", "门")] for k in ("a + b", "a < b", "a + 1", "a == b")]
    return table(["32 位", "它少做了什么", "级", "门"], rows, align="..rr")


@gen("adders_three")
def three(pg, pos, kw, cap):
    out = _score("special")
    _bound(kw, out)
    rows = [[code(k), s] + [need(out, rf"^\s*{re.escape(k)}\s.*?{f}\s+(\d+)", None) for f in ("级", "门")]
            for k, s in (("a + b + c", "Yosys 自己先压缩一次"), ("(a + b) + c", "逼它先把 <code>a + b</code> 算完"))]
    return table(["三个 32 位数", "怎么做的", "级", "门"], rows, align="..rr")


@gen("adders_settle")
def settle(pg, pos, kw, cap):
    out = _score("settle")
    _bound(kw, out)
    rows = [[NAME[k]] + [need(out, rf"^\s*N=32\s+{k}\s.*?{f}\s+([\d.]+)", None) for f in ("数出来", "最久", "平均")] for k in ("ripple", "cskip", "csel", "koggestone")]
    return table(["32 位", "数出来的级数", "仿真里等得最久的一次", "随机数平均"], rows, align=".rrr")

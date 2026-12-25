"""clocked 一章的生成器。"""
import re

from genlib import GenError, code, gen, run, table

# 正文是按这个结果写的。工具换了版本、结果变了，构建要报错，而不是让正文悄悄说错
WANT = {("<=", "一", "q1"): "对对2", ("<=", "一", "q2"): "对对2", ("<=", "两", "q1"): "对对2", ("<=", "两", "q2"): "对对2",
        ("=", "一", "q1"): "错错1", ("=", "一", "q2"): "对对2", ("=", "两", "q1"): "错错2", ("=", "两", "q2"): "错对2"}


@gen("clocked_order")
def order(pg, pos, kw, cap):
    """make order 的输出排成一张表：两句赋值的八种写法，两个仿真器和综合各说什么。"""
    res = run("make -s order", "labs/clocked")
    rows, seen = [], {}
    for m in re.finditer(r"^(<=|=)\s+(一|两)个块，先 (q1|q2) 后 q\d\s+(对|错，\d+ ns)\s+(对|错，\d+ ns)\s+(\d)$", res.out, re.M):
        op, blocks, first, icarus, veri, ffs = m.groups()
        seen[(op, blocks, first)] = icarus[0] + veri[0] + ffs
        lines = [f"q1 {op} d;", f"q2 {op} q1;"]
        if first == "q2":
            lines.reverse()

        def mark(t: str) -> str:
            return '<span class="yes">✓</span>' if t == "对" else f'<span class="no">✗</span> <small>{t[2:]} 时不对</small>'
        rows.append([f"{code(lines[0])} {code(lines[1])}", f"{blocks}个块", mark(icarus), mark(veri), ffs])
    if seen != WANT:
        raise GenError(f"make order 的结果和正文说的不一样：{seen}\n{res.out}")
    pg.stats["run"] += 1
    return table(["两句赋值（按书写的次序）", "写在", "Icarus 仿真", "Verilator 仿真", "综合出的触发器"], rows, align="....c")

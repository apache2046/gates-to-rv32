"""“位、向量与数”一章的生成器：四态运算表（给部件用的数据）、位宽和符号的规则表。数字全部来自 labs/bits 的仿真输出。"""
import re

from genlib import GenError, code, data_block, escape, gen, run

LAB = "labs/bits"

# 规则表的次序和说明。式子要和 tb_rules.sv 里的一字不差；仿真里多出来或者少了一行都会报错
RULES = [
    ("加、减、按位：取两个操作数里宽的一个，再和 <code>y</code> 比，还是取宽的", [
        ("a + b", "按 8 位算，进位留住了"),
        ("{a + b}", "花括号里各算各的，8 位传不进去，进位丢了"),
        ("a - b", "12 − 6"),
        ("~a", "先补成 8 位，再取反：补上的 0 也翻成了 1"),
        ("{~a}", "先按 4 位取反，再补 0")]),
    ("移位：只看左边的操作数", [
        ("a << 1", "移出去的那一位有地方放"),
        ("{a << 1}", "只有 4 位，最高位移出去丢了")]),
    ("比较、逻辑、缩减：结果都是 1 位", [
        ("a > b", "两边先补成一样宽再比"),
        ("a && b", "都不是 0，所以是 1"),
        ("&a", "四位不全是 1"),
        ("|a", "四位里有 1")]),
    ("拼接、复制、切片、选择", [
        ("{a, b}", "各段位数加起来"),
        ("{2{a}}", "重复两遍"),
        ("a[3:2]", "取了几位就是几位，而且总是无符号"),
        ("s ? a : w", "两路里取宽的：<code>w</code> 有 6 位")]),
    ("常数和尺寸转换", [
        ("a + 1", "没写位宽的 1 是 32 位，把整个式子拉到了 32 位"),
        ("a + 1'b1", "写了位宽就不会"),
        ("5'(a + b)", "和赋给一个 5 位的信号一样：先补成 5 位再加")]),
    ("有符号还是无符号：<em>所有</em>操作数都有符号，才按有符号算", [
        ("$signed(a)", "−4：左边补符号位"),
        ("$signed(a) + $signed(b)", "−4 + 6 = 2"),
        ("$signed(a) + b", "混进一个无符号的 <code>b</code>，又成了 12 + 6"),
        ("$signed(a + b)", "括号里也是各算各的：先按 4 位加完了"),
        ("$signed(a) >>> 1", "−4 ÷ 2 = −2，左边补符号位"),
        ("{$signed(a) >>> 1}", "拼接的结果是无符号数，外面只补 0")]),
]


@gen("bits_table4")
def table4(pg, pos, kw, cap):
    """0 / 1 / x / z 的运算表，嵌进页面给 fourstate 部件用。"""
    out = run("make -s table4", LAB).out
    tab = {a + b + s: rest.split() for a, b, s, rest in re.findall(r"^T (\S) (\S) (\S) \| (.*)$", out, re.M)}
    if len(tab) != 64 or any(len(v) != 10 for v in tab.values()):
        raise GenError(f"四态表读到 {len(tab)} 行，应当是 64 行、每行 10 个\n{out[-500:]}")
    return data_block("data-table4", tab)


@gen("bits_rules")
def rules(pg, pos, kw, cap):
    """位宽和符号的规则，逐条实测。"""
    out = run("make -s rules", LAB).out
    got = {e.strip(): (int(n), v) for e, n, v in re.findall(r"^R (.*) \| (\d+) \| ([01]{8})$", out, re.M)}
    want = [e for _, items in RULES for e, _ in items]
    if set(got) != set(want):
        raise GenError(f"规则表和仿真对不上，差在 {set(got) ^ set(want)}")
    o = ['<div class="tbl"><table><thead><tr><th>式子</th><th>自己几位</th><th>放进 8 位的 <code>y</code></th><th>为什么</th></tr></thead><tbody>']
    for title, items in RULES:
        o.append(f'<tr><td colspan="4" style="background:var(--paper2);font-weight:650">{title}</td></tr>')
        for e, why in items:
            n, v = got[e]
            sg = f"（{int(v, 2) - 256}）".replace("-", "−") if "$signed" in e and v[0] == "1" else ""
            o.append(f'<tr><td style="white-space:nowrap">{code(e)}</td><td>{n}</td><td style="white-space:nowrap">'
                     f'<code>{escape(v[:4])}_{escape(v[4:])}</code>　{int(v, 2)}{sg}</td><td>{why}</td></tr>')
    return "".join(o) + "</tbody></table></div>"

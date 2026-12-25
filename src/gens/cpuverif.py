"""《把处理器测到放心》（cpuverif）的表、数据图和部件数据。每个数都来自 cpu/single 里的一次真实运行。"""
import json
import re
from collections import Counter

import chart
import runner
import wave
from env import ROOT
from genlib import GenError, chart_figure, data_block, gen, table

LAB = "cpu/single"
CORE = ["cpu/single/Makefile", "cpu/single/core_single.sv", "cpu/single/verif/verif.mk"]        # 公用的零件、测试台和工具由 src/deps.py 带上


def measure(target: str, *scope: str) -> dict:
    """运行一条 make 目标，取回它最后一行的 JSON。只有 scope 里的文件变了才重新运行。"""
    res = runner.run(f"make -s {target} JSON=1", LAB, scope=[*CORE, *scope], timeout=14400)
    if res.rc:
        raise GenError(f"make {target} 返回 {res.rc}\n{res.out[-1500:]}")
    return json.loads(res.out.splitlines()[-1])


def tick(s: str) -> str:
    """`代码` → <code>。"""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", s)


# ─────────────────────────── 功能覆盖 ───────────────────────────
@gen("cpuverif_cover")
def cover(pg, pos, kw, cap):
    d = measure("cover", "cpu/single/verif/cover.py", "cpu/tests/hex/small/rv32ui")
    suites = list(d)
    first = [e for e in d[suites[0]] if e != "执行的指令总数"]
    wide = first.index("往回跳的 jal")
    # 正文说：官方测试里 jalr 的目标从来不是奇数；最后几行前三列几乎全是 0，--wide 那一列没有 0
    if d["41 个官方测试"]["jalr 的目标地址最低位是 1"] or any(d[s][e] for s in suites[1:3] for e in first[wide:]) or not all(d[suites[3]][e] for e in first):
        return pg.error(f"cpuverif_cover：和正文的说法对不上：{d}")
    rows = [["执行的指令总数", *(f"{d[s]['执行的指令总数']:,}" for s in suites)]]
    for e in first:
        rows.append([tick(re.sub(r"\b(jalr|jal|x0|sb|sh|lb|lh|rd|rs1)\b", r"`\1`", e)), *(f"{d[s][e]:,}" if d[s][e] else '<span class="no">0</span>' for s in suites)])
    return table(["情形", "10 个<br>示例程序", "41 个<br>官方测试", "20 个<br>随机程序", "20 个，<br>加 <code>--wide</code>"], rows, align=".rrrr")


# ─────────────────────────── 七个错误，六道防线 ───────────────────────────
WHAT = {"lsu__lh": "`lh` 的符号位看错了一位", "core_single__bge": "`bge` 按无符号数比较", "decoder__srai": "`srai` 当成了 `srli`", "core_single__jalr": "`jalr` 没有清掉目标的最低位",
        "decoder__sltiu": "立即数运算也看第 30 位", "core_single__retx0": "只错在退休口：写 `x0` 也报数据", "decoder__far": "分支偏移的第 11 位取成了符号位"}


@gen("cpuverif_matrix")
def matrix(pg, pos, kw, cap):
    d = measure("matrix", "cpu/single/bugs", "cpu/single/verif/matrix.py", "cpu/tests/hex/small/rv32ui")
    if any(d["rows"][0]["by"]):
        return pg.error("cpuverif_matrix：没有改动的处理器也被判为有错")
    rows = []
    for n, r in enumerate(d["rows"][1:], 1):
        cells = [f"<b>{n}</b>　" + tick(WHAT[r["bug"]])]
        for (net, _), how in zip(d["nets"], r["by"]):
            how = how.split("，")[0]                                       # “fib，不停机”只留程序名，免得折行
            shown = f"<code>{how}</code>" if net == "形式验证" else f"<small>{how}</small>"
            cells.append(f'<span style="white-space:nowrap"><span class="yes">✓</span> {shown}</span>' if how else '<span class="no">✗</span>')
        rows.append(cells)
    heads = [a.replace("--wide", "<code>--wide</code>") + f"<br><small>{b}</small>" for a, b in d["nets"]]
    return table(["改坏了哪里", *heads], rows) + ('<p class="runcap">每一格是一次真实的运行（<code>make matrix</code>）。✓ 后面写着在哪个程序、几个程序，或者哪条断言上露馅。'
                                               '没有改动的处理器六道全部通过。</p>')


# ─────────────────────────── 自动埋错误，给测试打分 ───────────────────────────
@gen("cpuverif_mutants")
def mutants(pg, pos, kw, cap):
    d = measure("mutants", "cpu/single/verif/mutants.py", "cpu/single/verif/core_mut.sv", "cpu/tests/hex/small/rv32ui")
    n = d["n"]
    bars = [(name, round(100 * k / n, 1)) for name, k in d["score"]]
    rows = [[name, f"{k}", f"{100 * k / n:.1f}%", f"{n - k}"] for name, k in d["score"]]
    c = chart.hbar_chart(bars, title=f"{n} 处错误里抓住了百分之几", unit="%", w=640, vmax=100)
    s = [k for _, k in d["score"]]
    same = sum(not m["diff"] for m in d["left"])
    if (n, len(d["left"]), same) != (300, 43, 20) or s[4] != s[3]:       # 正文说：漏掉 43 处，20 处完全相同；20 个加到 200 个，一处也没有多抓
        return pg.error(f"cpuverif_mutants：和正文的说法对不上：漏掉 {len(d['left'])}，相同 {same}，{d['score']}")
    return chart_figure(pg, [c], cap, ["测试", "抓住几处", "占", "漏掉几处"], rows, ident="cpuverif_mutants")


def reason(m: dict) -> str:
    """一处幸存的错误属于哪一类：看它在源文件里的那一行，和哪个输出不一样。"""
    name, _, no = m["src"][-1].partition(":")
    line = (ROOT / "cpu" / ("single" if name == "core_single.sv" else "common") / name).read_text(encoding="utf-8").split("\n")[int(no) - 1]
    if "regs[0]" in m["diff"] or "alu_y[0] && !ctrl.jalr" in line:
        return "never"                                                   # x0 自己的存储单元；PC 的最低位，它本来就是 0
    if name == "decoder.sv":
        return "decoder"
    for key, rx in (("re", "assign dmem_re"), ("stop", "assign stop"), ("flag", "assign illegal"), ("pc", "pc_plus4")):
        if re.search(rx, line):
            return key
    return "?"


@gen("cpuverif_alive")
def alive(pg, pos, kw, cap):
    d = measure("mutants", "cpu/single/verif/mutants.py", "cpu/single/verif/core_mut.sv", "cpu/tests/hex/small/rv32ui")
    changed = [m for m in d["left"] if m["diff"]]
    n, found = Counter(map(reason, changed)), Counter(reason(m) for m in changed if m["fv"])
    if n != {"decoder": 11, "re": 5, "pc": 2, "stop": 2, "flag": 1, "never": 2} or found != {"decoder": 11, "re": 3, "pc": 2, "stop": 2}:
        return pg.error(f"cpuverif_alive：和正文的说法对不上：{dict(n)}，求解器抓住 {dict(found)}")
    rows = [("译码器里认出非法指令的那几条判断", "decoder", "测试程序里只有合法的指令"),
            ("<code>dmem_re</code>，“这个周期要读”", "re", "测试台的存储器不看这根线，不管要不要读，都把数据送出来"),
            ("PC 的高位和第 1 位", "pc", "程序都放在最低的几十 KiB 里，地址又都是 4 的倍数，这些位从来没有变成过 1"),
            ("<code>stop</code>，停机和非法指令时按住处理器", "stop", "停机以后没有人再看，非法指令又没有出现过"),
            ("<code>illegal</code>，报告非法指令的那根线", "flag", "同上"),
            ("<code>x0</code> 自己的存储单元，PC 的最低位", "never", "程序永远看不到：读 <code>x0</code> 总是 0，PC 总是偶数")]
    return table(["改在哪里", "几处", "测试为什么看不见", "求解器抓住"], [[a, str(n[k]), c, str(found[k])] for a, k, c in rows], align=".r.r")


# ─────────────────────────── 形式验证的反例 ───────────────────────────
@gen("cpuverif_trace")
def trace(pg, pos, kw, cap):
    """正文讲解反例时引用的几个数，和波形里的真值核对。都对就什么也不显示，有一个不对就报错。"""
    rel = "build/fv_core_single_misaligned_bmc/engine_0/trace.vcd"
    vcd = wave.Vcd(runner.run("make fv MISALIGNED=1", LAB, save=[rel]).files[rel])
    for item in kw["at"].split():
        name, _, want = item.partition("=")
        have = wave.fmt_value(vcd.get(f"fv_core.{name}").at(15), "hex")          # 第 15 个时间单位：复位之后的第一个周期
        if have != want:
            return pg.error(f"cpuverif_trace：反例变了，{name} 是 {have}，正文写的是 {want}")
    return ""


# ─────────────────────────── 核对的速度 ───────────────────────────
@gen("cpuverif_speed")
def speed(pg, pos, kw, cap):
    d = measure("speed", "cpu/single/verif/speed.py")
    v = [x for _, x in d["rows"]]
    if not (0.6 < v[1] / v[0] < 0.85 and v[4] / v[2] > 0.9 and v[2] / v[0] > 40):
        return pg.error(f"cpuverif_speed：和图注的说法对不上：{d['rows']}")
    rows = [[name, f"{x / 1e4:,.1f} 万"] for name, x in d["rows"]]
    c = chart.hbar_chart([(name, round(v / 1e4, 1)) for name, v in d["rows"]], title="每秒 CPU 时间执行多少万条指令", unit=" 万", w=700)
    return chart_figure(pg, [c], cap, ["怎样核对", "每秒多少条"], rows, ident="cpuverif_speed")


# ─────────────────────────── 自动缩短：给部件的数据 ───────────────────────────
@gen("cpuverif_shrink")
def shrink(pg, pos, kw, cap):
    d = measure("shrink BUG=core_single__jalr", "cpu/single/bugs/core_single__jalr.sv", "cpu/single/verif/shrink.py")
    left = list(d["lines"])                                              # 照记录重放一遍，结果必须和工具给出的相同
    for n, at, size, still in d["log"]:
        if n != len(left):
            return pg.error(f"cpuverif_shrink：记录说有 {n} 行，重放到这里是 {len(left)} 行")
        if still:
            del left[at:at + size]
    if [t.split() for t in left] != [t.split() for t in d["last"]]:
        return pg.error(f"cpuverif_shrink：重放剩下 {left}，工具说是 {d['last']}")
    text = runner.run("make shrink BUG=core_single__jalr", LAB).out         # 正文里显示的那一次：次数和剩下的几行都要相同
    if f"→ {len(left)} 行，一共试了 {len(d['log'])} 次" not in text or any(t.strip() not in text for t in left) or len(left) != 4:
        return pg.error(f"cpuverif_shrink：和正文里那次运行对不上：这里试了 {len(d['log'])} 次，剩 {len(left)} 行")
    return data_block("shrink-walk", {"lines": d["lines"], "log": d["log"]})

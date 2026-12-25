"""项目 4《给处理器加几条指令》（newinsn）的数据图：谁抓得到哪种错、四个函数和 SHA-256 各快多少、几种写法的面积。

数据全部来自 cpu/zbb 里的 make 目标，正文引用的数写在参数里，对不上就构建失败。
"""
import json
import re

import chart
import markup
import runner
from genlib import GenError, chart_figure, code, gen, table

LAB = "cpu/zbb"
RTL = [f"{LAB}/sol/rtl", "cpu/common", "cpu/trap/core_trap.sv", "cpu/trap/csr.sv"]
SIM = ["cpu/tb/machine.sv", "cpu/tb/tb_cpu.sv", f"{LAB}/Makefile"]


def measured(cmd: str, scope: list[str], timeout: int = 3600) -> str:
    """在 cpu/zbb 里跑一条命令；只依赖 scope 里的文件，别的文件变了不用重跑。"""
    res = runner.run(cmd, LAB, scope=scope, timeout=timeout)
    if res.rc:
        raise GenError(f"`{cmd}`（{LAB}）返回 {res.rc}\n{res.out[-1200:]}")
    return res.out


# ─────────────────────────── 谁抓得到哪种错 ───────────────────────────
@gen("newinsn_defences")
def defences(pg, pos, kw, cap):
    scope = RTL + SIM + [f"{LAB}/judge", f"{LAB}/bugs", f"{LAB}/tests/hex", f"{LAB}/tools", f"{LAB}/sol/prove", "cpu/tb/rv_spec.sv"]
    scope += [f"tools/{n}.py" for n in ("rvasm", "rvsim", "rvgen", "rvcheck", "rvtests")]
    d = json.loads(measured("make -s defences JSON=1", scope, timeout=7200).splitlines()[-1])
    names, rows = d["checks"], d["rows"]
    if any(c["caught"] for c in rows[0]["cells"].values()):
        raise GenError("newinsn_defences：没有改坏的处理器也有一道没通过")
    caught = {r["no"]: [c for c in names if r["cells"][c]["caught"]] for r in rows[1:]}
    for item in filter(None, kw.get("must", "").split(";")):                 # "Z7=sweep,proof"
        no, _, want = item.partition("=")
        if sorted(caught[no]) != sorted(filter(None, want.split(","))):
            raise GenError(f"newinsn_defences：正文说 {no} 被 {want or '谁也没有'} 抓到，实测是 {caught[no]}")
    for item in filter(None, kw.get("total", "").split(";")):                # "official=3"
        c, _, n = item.partition("=")
        if sum(c in v for v in caught.values()) != int(n):
            raise GenError(f"newinsn_defences：正文说 {c} 抓到 {n} 个，实测 {sum(c in v for v in caught.values())} 个")
    out = []
    for r in rows[1:]:
        cells = [f'<b>{r["no"]}</b>　{markup.inline(r["what"], pg)}']
        for c in names:
            x = r["cells"][c]
            cells.append(f'<span class="yes">✓</span><br><small>{markup.inline(x["how"], pg)}</small>' if x["caught"] else '<span style="color:var(--ink3)">·</span>')
        out.append(cells)
    out.append(["<b>一共抓到</b>"] + [f"<b>{sum(c in v for v in caught.values())}</b> / {len(caught)}" for c in names])
    css = "<style>[id^='ex-'] .code pre{font-size:12.6px}.tdef td{padding:6px 8px;font-size:13.6px;line-height:1.5}.tdef small{font-size:11.6px;color:var(--ink3)}.tdef td:first-child{min-width:17em}</style>"
    return css + table(["犯了什么错"] + list(names.values()), out, align="." + "c" * len(names), cls="tdef") + (f'<p class="runcap">{markup.inline(cap, pg)}</p>' if cap else "")


# ─────────────────────────── 快了多少 ───────────────────────────
@gen("newinsn_speed")
def speed(pg, pos, kw, cap):
    seed = kw.get("seed", "2026")
    out = measured(f"make -s ex-fast SOL=1 SEED={seed}", RTL + SIM + [f"{LAB}/judge/judge.py", f"{LAB}/judge/base.s", f"{LAB}/judge/ref.py", f"{LAB}/sol/fast.s", "tools/rvasm.py", "tools/rvsim.py"])
    rows = re.findall(r"^\s+(length|clamp|swap|count)\s+(\S+(?: \S+)*?)\s{2,}(\d+)\s+(\d+)\s+([\d.]+) 倍", out, re.M)
    if len(rows) != 4:
        raise GenError(f"newinsn_speed：认不出 ex-fast 的表格\n{out}")
    sha = json.loads(measured("make -s sha SOL=1 JSON=1", RTL + SIM + [f"{LAB}/c"]).splitlines()[-1])
    data = [(f"{n}：{w.replace(' ', '')}", int(a), int(b)) for n, w, a, b, _ in rows]
    data.append(("SHA-256：C 程序", sha["rows"][0]["cycles"], sha["rows"][1]["cycles"]))
    ratio = {label.split("：")[0]: a / b for label, a, b in data}
    for item in filter(None, kw.get("must", "").split(";")):                 # "SHA-256=1.33"
        n, _, v = item.partition("=")
        if f"{ratio[n]:.2f}" != v:
            raise GenError(f"newinsn_speed：正文说 {n} 快到 {v} 倍，实测 {ratio[n]:.2f}")
    c = chart.hbar_chart([(label, round(a / b, 2)) for label, a, b in data], title="用上新指令以后，快到原来的几倍", unit=" 倍", w=700, bar=20, gap=13)
    body = [[label.split("：")[1] + f"（{code(label.split('：')[0])}）" if not label.startswith("SHA") else label, f"{a:,}", f"{b:,}", f"{a / b:.2f} 倍"] for label, a, b in data]
    return chart_figure(pg, [c], cap, ["", "只用 RV32I（周期）", "用上 Zbb（周期）", "快到"], body, ident="newinsn_speed")


# ─────────────────────────── 面积 ───────────────────────────
WAYS = [("base", "原来的 10 种运算", "../common/alu_pkg.sv", "../common/alu.sv"),
        ("each", "一条指令一个表达式", "sol/rtl/alu_pkg.sv", "alt/alu_each.sv"),
        ("rtl", "合用取反器和比较器", "sol/rtl/alu_pkg.sv", "sol/rtl/alu.sv"),
        ("small", "五种移位再合用一个", "sol/rtl/alu_pkg.sv", "sol/small/alu.sv"),
        ("onezero", "clz、ctz 再合用一个", "sol/rtl/alu_pkg.sv", "alt/alu_onezero.sv"),
        ("onecount", "三种计数合用一个", "sol/rtl/alu_pkg.sv", "alt/alu_onecount.sv")]


@gen("newinsn_area")
def area(pg, pos, kw, cap):
    ways = [w for w in WAYS if w[0] in kw["ways"].split(",")]
    cmd = "python3 -B ../../labs/alu/area.py --quick --json " + " ".join(f"alu:{p},{f}" for _, _, p, f in ways)
    scope = ["cpu/common/alu_pkg.sv", "cpu/common/alu.sv", "labs/alu/area.py"] + [f"{LAB}/{f}" for k, _, _, f in ways if k != "base"] + [f"{LAB}/sol/rtl/alu_pkg.sv"]
    got = {k: r for (k, *_), r in zip(ways, json.loads(measured(cmd, scope).splitlines()[-1]))}
    for item in filter(None, kw.get("must", "").split(";")):                 # "small=8178,38"
        k, _, v = item.partition("=")
        want = [int(x) for x in v.split(",")]
        if [got[k]["transistors"], got[k]["depth"]][:len(want)] != want:
            raise GenError(f"newinsn_area：正文说 {k} 是 {want}，实测 {got[k]['transistors']}、{got[k]['depth']} 级")
    c = chart.hbar_chart([(name, got[k]["transistors"]) for k, name, *_ in ways], title="ALU 的晶体管数（估计，不算连线）", w=700, bar=20, gap=13)
    first = got[ways[0][0]]["transistors"]
    body = [[name, code(f.replace("../common/", "cpu/common/")), f"{got[k]['transistors']:,}", "–" if k == ways[0][0] else f"{100 * (got[k]['transistors'] / first - 1):+.0f}%", f"{got[k]['depth']}"]
            for k, name, _, f in ways]
    return chart_figure(pg, [c], cap, ["写法", "文件", "晶体管", "和第一行比", "级数"], body, ident=kw.get("id", "newinsn_area"), align="..rrr")

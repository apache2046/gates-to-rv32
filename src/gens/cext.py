"""《C 扩展》一章的生成器。时空图和“正文里写的数要和量到的一致”这两样，用的是 gens/mext.py 里的。"""
from __future__ import annotations

import shlex
from html import escape

import chart
import markup
from genlib import chart_figure, gen, table

from gens.mext import CORE, VIEW, ask, draw_view, said

HERE = "labs/cext"
CENSUS = [f"{HERE}/census.py", "tools/rv_rvc.py", "tools/rvsim.py", "cpu/bench/*", "cpu/bench/runtime/*", "cpu/bench/kernels/*"]
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()


@gen("cext_what")
def cext_what(pg, pos, kw, cap):
    """n=99,472 fits=57：正文里写的总条数和能压缩的百分比"""
    d = ask("python3 -B census.py what --json", CENSUS, HERE)[0]
    n = sum(v for _, v, _ in d["insns"])
    fits = sum(s for _, _, s in d["insns"])
    said(kw, "n", f"{n:,}")
    said(kw, "fits", round(100 * fits / n))
    top = d["insns"][:12]
    bars = [(k, [100 * s / n, 100 * (v - s) / n]) for k, v, s in top]
    svg = chart.stack_hbar(bars, ["能写成 16 位的", "写不成的"], title="C 标准库：每种指令占全部的百分之几", unit="%", w=640, digits=1)
    tab = [[f"<code>{escape(k)}</code>", f"{v:,}", f"{100 * v / n:.1f}%", f"{100 * s / v:.0f}%"] for k, v, s in top]
    return chart_figure(pg, [svg], cap, ["指令", "条数", "占全部", "其中能写成 16 位"], tab, ident="cext_what")


@gen("cext_why")
def cext_why(pg, pos, kw, cap):
    d = ask("python3 -B census.py what --json", CENSUS, HERE)[0]
    left = [(r, v) for r, v in d["why"] if r]
    n = sum(v for _, v in left)
    svg = chart.hbar_chart([(r, 100 * v / n) for r, v in left], title="写不成 16 位的那些，卡在哪条规矩上（%）", unit="%", w=640)
    return chart_figure(pg, [svg], cap, ["卡在哪里", "条数", "占写不成的"], [[escape(r), f"{v:,}", f"{100 * v / n:.1f}%"] for r, v in left], ident="cext_why")


@gen("cext_regs")
def cext_regs(pg, pos, kw, cap):
    """popular=53 fixed=26：x8 – x15 和 x0、ra、sp 各占百分之几"""
    used = ask("python3 -B census.py regs --json", CENSUS, HERE)
    n = sum(used)
    said(kw, "popular", round(100 * sum(used[8:16]) / n))
    said(kw, "fixed", round(100 * sum(used[:3]) / n))
    svg = chart.col_chart([100 * u / n for u in used], [str(k) for k in range(32)], title="32 个寄存器各占全部操作数的百分之几", xlabel="寄存器号 x0 – x31；中间的 x8 – x15 只要 3 位就能表示", unit="%", pw=640, h=240)
    return chart_figure(pg, [svg], cap, ["寄存器", "名字", "次数", "占比"], [[f"x{k}", ABI[k], f"{used[k]:,}", f"{100 * used[k] / n:.1f}%"] for k in range(32)], ident="cext_regs")


@gen("cext_size")
def cext_size(pg, pos, kw, cap):
    rows = ask("python3 -B census.py size --json", CENSUS, HERE)
    said(kw, "libc", round(100 * (1 - rows[-1]["rv32imc"]["bytes"] / rows[-1]["rv32im"]["bytes"])))
    save = [(r["name"], 100 * (1 - r["rv32imc"]["bytes"] / r["rv32im"]["bytes"])) for r in rows]
    svg = chart.hbar_chart(save, title="换成 rv32imc 之后，代码小了百分之几", unit="%", w=560)
    tab = []
    for r in rows:
        a, b = r["rv32im"], r["rv32imc"]
        ran = b["ran"]
        tab.append([escape(r["name"]), f"{a['bytes']:,}", f"{b['bytes']:,}", f"{100 * b['short'] / b['insns']:.0f}%", f"{100 * b['ran_short'] / ran:.0f}%" if ran else "—",
                    f"{4 - 2 * b['ran_short'] / ran:.2f}" if ran else "—"])
    return chart_figure(pg, [svg], cap, ["程序", "rv32im 字节", "rv32imc 字节", "写着的 16 位指令", "执行到的 16 位指令", "执行一条平均取几个字节"], tab, ident="cext_size")


@gen("cext_view")
def cext_view(pg, pos, kw, cap):
    """和 mext_view 一样，程序在 labs/cext/prog 里，默认的配置多开一个 C_EXT"""
    config = kw.get("config", "ideal,C_EXT=1")
    cmd = f"python3 -B sysview.py ../cext/prog/{kw['prog']}.s --config {config} --n {kw.get('n', '24')} --json" + (f" --at {kw['at']}" if "at" in kw else "")
    d = ask(cmd, [f"{HERE}/prog/{kw['prog']}.s", *VIEW])
    cuts = [tuple(int(v) for v in c.split("-")) for c in kw["cut"].split(",")] if "cut" in kw else []
    f = draw_view(d, cuts=cuts, skip=tuple(s.replace("_", " ") for s in kw.get("skip", "").split(";") if s), label_w=float(kw.get("label", 178)))
    for w in f.lint():
        pg.warns.append(f"时空图 {kw.get('id')}：{w}")
    pg.stats["fig"] += 1
    shown = f"make view-{kw['prog']}" + (f" AT={kw['at']}" if "at" in kw else "") + (f" T={kw['n']}" if "n" in kw else "") + (f" C={shlex.quote(config)}" if "config" in kw else "")
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=kw.get("id"), src="core_sys 仿真 · " + shown)


def worth(kw):
    rows = ask("python3 -B worth.py --json", [f"{HERE}/worth.py", "labs/mext/sysview.py", "cpu/bench/*", *CORE], HERE)
    return rows, sorted({r["size"] for r in rows}), list(dict.fromkeys(r["name"] for r in rows))


@gen("cext_miss")
def cext_miss(pg, pos, kw, cap):
    """at="coremark:1024:1:6.0 …"：正文里写的，哪个程序、cache 多大、有没有 C 扩展：每千条指令 miss 几次；slower="coremark:8192:0.2 …"：慢了百分之几"""
    rows, sizes, names = worth(kw)
    get = {(r["name"], r["size"], r["c"]): r for r in rows}
    for item in kw.get("at", "").split():
        n, s, c, v = item.split(":")
        r = get[(n, int(s), int(c))]
        said({item: v}, item, f"{1000 * r['ic_miss'] / r['instructions']:.1f}")
    for item in kw.get("slower", "").split():
        n, s, v = item.split(":")
        x, y = get[(n, int(s), 0)], get[(n, int(s), 1)]
        said({item: v}, item, f"{100 * (y['cycles'] / x['cycles'] - 1):.1f}")
        # 正文还说：指令一条不多，cache 够大时多出来的周期都在改向上
        if x["instructions"] != y["instructions"] or (int(s) == 8192 and not 0.8 < (y["why"]["branch"] - x["why"]["branch"]) / (y["cycles"] - x["cycles"] + x["why"]["fetch"] - y["why"]["fetch"] + x["why"]["front"] - y["why"]["front"]) < 1.2):
            raise ValueError(f"{item}：多出来的周期不在改向上")
    charts = [chart.line_chart([(isa, [1000 * get[(n, s, c)]["ic_miss"] / get[(n, s, c)]["instructions"] for s in sizes]) for c, isa in ((0, "rv32im"), (1, "rv32imc"))],
                               [f"{s // 1024}K" if s >= 1024 else str(s) for s in sizes], title=f"{n}：每千条指令 miss 几次", xlabel="I-cache 的大小（字节）", pw=250, h=250) for n in names]
    tab = []
    for n in names:
        for s in sizes:
            x, y = get[(n, s, 0)], get[(n, s, 1)]
            tab.append([escape(n), f"{s:,}", *(f"{1000 * r['ic_miss'] / r['instructions']:.1f}" for r in (x, y)), f"{x['cycles']:,}", f"{y['cycles']:,}", f"{100 * (1 - y['cycles'] / x['cycles']):.1f}%"])
    return chart_figure(pg, charts, cap, ["程序", "I-cache 字节", "rv32im 每千条 miss", "rv32imc 每千条 miss", "rv32im 周期", "rv32imc 周期", "省了"], tab, ident="cext_miss")


@gen("cext_cost")
def cext_cost(pg, pos, kw, cap):
    """C_EXT 关掉、打开、打开但是不许综合器拆开展开器的边界，各要多少资源。
    正文里写的数：lut= keep= 查找表多百分之几（后两行），area= 标准单元多百分之几，rvc= 展开器自己多少 µm²，mhz= 三行的频率，part= 展开器是流水线乘法器的几分之一，extra= 揉在一起多用几个查找表"""
    scope = ["labs/mext/fpga.py", "cpu/sys/rtl", "cpu/sys/tb/synth_sys.sv", "cpu/sys/flow.py"]
    fpga = ask("python3 -B fpga.py --core off_fastmul off_fastmul,C_EXT=1 --seeds 3 --json", scope, "labs/mext")
    fpga.append(ask("python3 -B keep.py --json", [f"{HERE}/keep.py", *scope], HERE))

    def synth(name, table):
        return ask(f"python3 -B tools/asic.py synth {name} --table {table} --json", [table, "tools/asic.py", "cpu/sys/rtl"], ".")["area"]
    area = [synth(n, f"{HERE}/designs.txt") for n in ("cext_off", "cext_on", "cext_rvc")]
    mul = synth("mext_fast", "labs/mext/designs.txt") - synth("mext_slow", "labs/mext/designs.txt")
    more = [round(100 * (r["LUT"] / fpga[0]["LUT"] - 1)) for r in fpga]
    for key, value in (("lut", more[1]), ("keep", more[2]), ("area", round(100 * (area[1] / area[0] - 1))), ("rvc", f"{area[2]:,.0f}"),
                       ("mhz", ",".join(f"{r['mhz']:.0f}" for r in fpga)), ("part", round(mul / area[2])), ("extra", fpga[1]["LUT"] - fpga[2]["LUT"])):
        said(kw, key, value)
    chip = [f"{area[0]:,.0f}", f"{area[1]:,.0f}（+{100 * (area[1] / area[0] - 1):.0f}%）", "—"]
    rows = [[name, f"{r['LUT']:,}" + (f"（+{more[k]}%）" if k else ""), f"{r['mhz']:.0f}（{r['all'][0]:.0f} – {r['all'][-1]:.0f}）", chip[k]]
            for k, (name, r) in enumerate(zip(("只认 32 位的指令", "加上 C 扩展", "加上 C 扩展，展开器单独化简"), fpga))]
    return table(["配置", "ECP5 查找表", "最高频率 MHz（3 个种子）", "sky130 标准单元 µm²"], rows, "." + "r" * 3)

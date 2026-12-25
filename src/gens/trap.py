"""《异常、中断与特权级》（trap）的数据图和部件数据：时空图、一次中断的时间账、等待的分布、两颗核的源代码对照、错误与防线、代价。
所有的数都来自 cpu/trap 里的真实运行。"""
import difflib
import json
import re

import chart
import markup
import runner
from figlib import Fig
from genlib import GenError, chart_figure, code, data_block, escape, gen, run, table
from hilite import highlight

LAB = "cpu/trap"
CORE = [f"{LAB}/core_trap.sv", f"{LAB}/csr.sv", f"{LAB}/trapview.sv", "cpu/common", "cpu/tb", "tools/pipeview.py"]


def measured(cmd: str, scope: list[str], timeout: int = 7200, cwd: str = LAB) -> str:
    """和 genlib.run 一样，只是把依赖写明：别的文件改了，慢的命令不必重跑。"""
    res = runner.run(cmd, cwd, scope=scope, timeout=timeout)
    if res.rc:
        res.forget()
        raise GenError(f"`{cmd}`（{cwd}）返回 {res.rc}\n{res.out[-1500:]}")
    return res.out


def drawn(pg, f: Fig, cap: str, ident: str, src: str) -> str:
    for w in f.lint():
        pg.warns.append(f"图 {ident}：{w}")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=ident, src=src)


# ─────────────────────────── 时空图 ───────────────────────────
def short(text: str) -> str:
    """反汇编出来的写法换成源程序里的伪指令。前几条和《五级流水》两章的图一致，后几条是 CSR 指令。"""
    for a, b in ((r"^addi zero, zero, 0$", "nop"), (r"^addi (\w+), zero, (-?\w+)$", r"li \1, \2"), (r"^addi (\w+), (\w+), 0$", r"mv \1, \2"),
                 (r"^jal zero, (.+)$", r"j \1"), (r"^bne (\w+), zero, ", r"bnez \1, "), (r"^csrrs (\w+), (\w+), zero$", r"csrr \1, \2"),
                 (r"^csrrw zero, (\w+), (\w+)$", r"csrw \1, \2"), (r"^csrrsi zero, (\w+), (\w+)$", r"csrsi \1, \2")):
        text = re.sub(a, b, text)
    return "（数据）" if text.startswith(".word") else text


@gen("trap_pipe")
def trap_pipe(pg, pos, kw, cap):
    """prog= 程序  t0= t1= 周期范围  marks="8:ecall 在 MEM;16:mret 在 MEM" 给几个周期写说明  hl=地址 突出的一行  bug= 换一颗改坏的核"""
    prog, t0, t1 = kw["prog"], int(kw["t0"]), int(kw["t1"])
    bug = f" BUG={kw['bug']}" if "bug" in kw else ""
    out = measured(f"make -s pipe-{prog} VIEW=--json{bug}{' PLUS=' + kw['plus'] if 'plus' in kw else ''}",
                   CORE + [f"{LAB}/prog/{prog}.s"] + ([f"{LAB}/bugs/{kw['bug']}.sv"] if bug else []))
    d = json.loads(out.splitlines()[-1])
    if t1 > d["cycles"]:
        raise GenError(f"trap_pipe：{prog} 只有 {d['cycles']} 个周期")
    rows = [r for r in d["rows"] if any(t0 <= int(t) <= t1 for t in r["stages"]) or (r["killed"] is not None and t0 <= r["killed"] + 1 <= t1)]
    marks = [(int(a), b) for a, _, b in (m.partition(":") for m in kw.get("marks", "").split(";") if m)]
    for t, words in marks:
        if ("MEM" in words and "进" in words or "mret" in words) and t not in d["traps"]:
            raise GenError(f"trap_pipe：第 {t} 个周期没有进出 trap（真正的是 {d['traps']}）")
    hl = [int(x, 16) for x in kw.get("hl", "").split(",") if x]
    n, lab, rh = t1 - t0 + 1, 214, 28
    cw = min(46.0, (856 - lab) / n)
    head = 40 if marks else 22
    w, h = lab + cw * n + 12, head + rh * len(rows) + 8
    f = Fig(w, h)
    for t, words in marks:
        x = lab + (t - t0) * cw
        f.rect(x, 17, cw, h - 21, "f-hot", 5, 'stroke-width="0" opacity=".55"')
        wide = len(words) * 6.2
        f.text(min(max(x + cw / 2, wide + 2), w - wide - 2), 8, words, 11.5, "t-hot", weight=700)
    f.text(lab - 10, head - 11, "时钟周期", 11.5, "f-dim", anchor="end")
    for k in range(n):
        f.text(lab + (k + 0.5) * cw, head - 11, str(t0 + k), 12, "f-ink2", mono=True, weight=600, over=True)
        f.line(lab + k * cw, head - 3, lab + k * cw, h - 4, role="io", width=.6)
    for i, r in enumerate(rows):
        y = head + i * rh
        if r["pc"] in hl:
            f.rect(1, y - 1, w - 2, rh - 1, "f-gold", 5, 'stroke-width="0" opacity=".75"')
        f.text(6, y + (rh - 5) / 2, f"{r['pc']:02x}", 11, "f-dim", anchor="start", mono=True)
        name = short(r["text"])
        f.text(36, y + (rh - 5) / 2, name, 12, "f-dim" if r["killed"] is not None else "f-ink", anchor="start", mono=name.isascii(), weight=700 if r["pc"] in hl else 600)
        if name.isascii() and len(name) * 7.25 > lab - 38:
            pg.warns.append(f"trap_pipe：指令文字太长 {name}")
        for t, st in r["stages"].items():
            t = int(t)
            if t0 <= t <= t1:
                x = lab + (t - t0) * cw
                f.rect(x + 1.5, y, cw - 3, rh - 5, f"f-{Fig.STAGE[st]}", 5, 'stroke-width="1.3"' + (' opacity=".5" stroke-dasharray="4 3"' if r["killed"] is not None else ""))
                f.text(x + cw / 2, y + (rh - 5) / 2, st, 11, f"t-{Fig.STAGE[st]}", mono=True, weight=700)
        if r["killed"] is not None and t0 <= r["killed"] + 1 <= t1:
            x, m = lab + (r["killed"] + 1 - t0 + .5) * cw, y + (rh - 5) / 2
            f.raw(f'<path d="M{x - 6:g},{m - 6:g} L{x + 6:g},{m + 6:g} M{x + 6:g},{m - 6:g} L{x - 6:g},{m + 6:g}" class="b-none s-hot" stroke-width="2.2"/>')
    if kw.get("show"):
        for item in kw["show"].split(";"):                     # "10:8"：地址 0x10 在第 8 个周期必须处在 MEM（正文引用的数）
            pc, _, t = item.partition(":")
            if not any(r["pc"] == int(pc, 16) and r["stages"].get(t) == "MEM" for r in d["rows"]):
                raise GenError(f"trap_pipe：0x{pc} 在第 {t} 个周期不在 MEM 段")
    return drawn(pg, f, cap, kw.get("id", f"trap_pipe_{prog}"), f"实测 · make pipe-{prog}")


# ─────────────────────────── 一次中断的时间线 ───────────────────────────
PART = {"wait": ("等", "gold", 0), "enter": ("进", "hot", 0), "return": ("回", "hot", 0),
        "vector": ("跳转", "ctl", 1), "save": ("存现场", "mem", 1), "which": ("看清是谁", "ctl", 1), "work": ("干正事", "comb", 1), "restore": ("取现场", "mem", 1)}


@gen("trap_timeline")
def trap_timeline(pg, pos, kw, cap):
    """tick.s 的第一次中断：每个周期花在谁身上。"""
    d = json.loads(measured("make -s irq-tick IRQFLAGS=--json", CORE + [f"{LAB}/prog/tick.s", f"{LAB}/irqtime.py"]).splitlines()[-1])
    sig = {t: (irq, mie) for t, irq, mie in d["signals"]}
    t0, t1 = min(sig), max(sig)
    lab, n = 92, t1 - t0 + 1
    cw = (850 - lab) / n
    f = Fig(860, 272)
    X = lambda t: lab + (t - t0) * cw                                       # noqa: E731
    for name, k, y, role in (("irq_timer", 0, 34, "hot"), ("MIE", 1, 70, "ctl")):
        f.wave(lab, y, "".join(str(sig[t][k]) for t in range(t0, t1 + 1)), cell=cw, h=18, role=role, name=name)
    for t in range(t0, t1 + 1):
        if t % 2 == 0:
            f.text(X(t) + cw / 2, 14, str(t), 10.5, "f-dim", mono=True)
    lanes = {"主程序": 110, "硬件": 154, "handler": 198}
    for name, y in lanes.items():
        f.text(lab - 10, y + 16, name, 13, "f-ink", anchor="end", weight=700)
        f.line(lab, y + 38, 850, y + 38, width=0.6, cls="f-dash")
    first = d["parts"][0]["from"]
    f.box(X(t0), lanes["主程序"], (first - t0) * cw - 2, 32, "累加", role="seq", size=12)
    f.box(X(d["again"]), lanes["主程序"], (t1 + 1 - d["again"]) * cw - 2, 32, "接着累加", role="seq", size=12)
    f.line(X(d["enter"]) + cw / 2, 26, X(d["enter"]) + cw / 2, lanes["硬件"] - 2, role="hot", width=1.2, dash=True)
    for p in d["parts"]:
        name, role, soft = PART[p["name"]]
        k = p["to"] - p["from"] + 1
        y = lanes["handler" if soft else "硬件"]
        b = f.box(X(p["from"]), y, k * cw - 2, 32, "", role=role, rx=5)
        f.text(b.cx, y + 10 if k * cw > 30 else b.cy, name, 12, "f-ink", weight=650)
        if k * cw > 30:
            f.text(b.cx, y + 24, f"{k} 个周期" if k * cw > 54 else str(k), 10.8, "f-ink2")
        elif p["name"] != "wait":
            pg.warns.append(f"trap_timeline：{p['name']} 只有 {k} 个周期，框里写不下")
    hw = sum(p["to"] - p["from"] + 1 for p in d["parts"] if p["name"] in ("enter", "return"))
    total = d["again"] - d["enter"]
    f.brace(X(d["enter"]), X(d["again"]), 238, f"主程序停了 {total} 个周期：硬件 {hw} 个，handler {total - hw} 个", up=False, role="hot", size=12.5)
    for item, got in (("total", total), ("hw", hw)):
        if item in kw and int(kw[item]) != got:
            raise GenError(f"trap_timeline：正文说 {item} = {kw[item]}，实测是 {got}")
    return drawn(pg, f, cap, "trap_timeline", "实测 · make irq-tick")


# ─────────────────────────── 嵌套 ───────────────────────────
@gen("trap_nest")
def trap_nest(pg, pos, kw, cap):
    """nest.s 跑两遍：handler 里重新打开中断，和不打开。waits="0,99" 是正文说的等待周期数。"""
    got = []
    for nest in (1, 0):
        out = measured(f"make -s who-nest IRQFLAGS=--json EQU=NEST={nest}", CORE + [f"{LAB}/prog/nest.s", f"{LAB}/irqtime.py"])
        got.append(json.loads(out.splitlines()[-1]))
    f = Fig(860, 378)
    lab, t0, t1 = 92, 61, max(d["cycles"] for d in got)
    k = (850 - lab) / (t1 + 1 - t0)
    X = lambda t: lab + (t - t0) * k                                        # noqa: E731
    role = {"主程序": "seq", "定时器中断": "ctl", "软件中断": "hot"}
    waits = []
    for i, d in enumerate(got):
        y0 = 18 + i * 192
        f.text(4, y0 - 6, ("handler 里重新打开中断：急的那个插队进来", "handler 里一直关着中断：急的那个只能等")[i], 13, "f-ink", anchor="start", weight=700)
        f.text(lab - 10, y0 + 98 + 44, "串口", 12, "f-ink2", anchor="end", weight=650)
        f.line(lab, y0 + 98 + 44, 850, y0 + 98 + 44, role="data", width=1.2)
        for lv, name in enumerate(("主程序", "第一层", "第二层")):
            y = y0 + 98 - lv * 32
            f.text(lab - 10, y + 12, name, 12, "f-ink2", anchor="end", weight=650)
            f.line(lab, y + 27, 850, y + 27, width=0.6, cls="f-dash")
        for p in d["parts"]:
            a, b = max(p["from"], t0), p["to"]
            y = y0 + 98 - p["level"] * 32
            box = f.box(X(a), y, (b + 1 - a) * k - 1, 24, "", role=role[p["who"]], rx=4)
            if box.w > 70:
                f.text(box.cx, box.cy, p["who"] + (" handler" if p["level"] and box.w > 130 else ""), 12, "f-ink", weight=650)
        soft = next(s for s in d["served"] if s["who"] == "软件中断")
        waits.append(soft["served"] - soft["asked"])
        y = y0 + 16
        f.wire((X(soft["asked"]) + k / 2, y - 6), "v", y + 12, role="hot", width=2)
        f.text(X(soft["asked"]) - 6, y - 2, "软件中断请求", 11.8, "t-hot", anchor="end", weight=700)
        if waits[-1]:
            f.wire((X(soft["asked"]) + k / 2, y + 4), "h", X(soft["served"]) + k / 2, role="hot", width=1.6, dash=True)
            f.text((X(soft["asked"]) + X(soft["served"])) / 2, y - 7, f"等了 {waits[-1]} 个周期", 12, "t-hot", weight=700)
        for t, c in d["uart"]:
            f.badge(X(t) + k / 2, y0 + 98 + 44, c, role="data", r=10.5)
    if waits != [int(x) for x in kw["waits"].split(",")]:
        raise GenError(f"trap_nest：正文说等了 {kw['waits']} 个周期，实测 {waits}")
    return drawn(pg, f, cap, "trap_nest", "实测 · make who-nest")


# ─────────────────────────── 从请求到响应 ───────────────────────────
@gen("trap_wait")
def trap_wait(pg, pos, kw, cap):
    d = json.loads(measured("make -s irqwait IRQFLAGS=--json", CORE + [f"{LAB}/irqtime.py", "tools/rvgen.py", "tools/rvasm.py"]).splitlines()[-1])
    ready = {int(k): v for k, v in d["ready"].items()}
    n, m = sum(ready.values()), d["masked"]
    if set(d["enter"]) != {"4"}:
        raise GenError(f"trap_wait：从响应到 handler 的第一条，不总是 4 个周期：{d['enter']}")
    if max(ready) != int(kw["most"]) or not 0.7 < ready[0] / n < 0.85:
        raise GenError(f"trap_wait：和正文对不上：{ready}")
    c = chart.col_chart([ready.get(k, 0) for k in range(max(ready) + 1)], [str(k) for k in range(max(ready) + 1)], xlabel="从请求到响应等了几个周期",
                        title=f"请求来的时候中断开着：{n} 次", unit=" 次", pw=260)
    bins = [(1, 10), (11, 20), (21, 40), (41, 80), (81, 10 ** 9)]
    got = [sum(a <= v <= b for v in m) for a, b in bins]
    names = [f"{a} – {b}" if b < 10 ** 8 else f"≥ {a}" for a, b in bins]
    e = chart.col_chart(got, names, xlabel="从请求到响应等了几个周期", title=f"请求来的时候中断关着：{len(m)} 次", unit=" 次", pw=320, series=2)
    rows = [["开着", str(k), str(v)] for k, v in sorted(ready.items())] + [["关着", a, str(b)] for a, b in zip(names, got)]
    return chart_figure(pg, [c, e], cap, ["中断开关", "等了几个周期", "次数"], rows, ident="trap_wait", align=".rr")


# ─────────────────────────── core_pipe → core_trap ───────────────────────────
@gen("trap_diff")
def trap_diff(pg, pos, kw, cap):
    """逐行对照两颗核的源代码：core_trap 就是 core_pipe 加上这些。"""
    old = (markup.ROOT / "cpu/pipe/core_pipe.sv").read_text(encoding="utf-8").rstrip("\n").split("\n")
    new = (markup.ROOT / LAB / "core_trap.sv").read_text(encoding="utf-8").rstrip("\n").split("\n")
    a0, b0 = next(i for i, t in enumerate(old) if t.startswith("module ")), next(i for i, t in enumerate(new) if t.startswith("module "))
    a, b = old[a0 + 1:], new[b0 + 1:]
    ops = difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
    kept = sum(i2 - i1 for tag, i1, i2, _, _ in ops if tag == "equal")
    added = sum(j2 - j1 for tag, _, _, j1, j2 in ops if tag != "equal")
    gone = sum(i2 - i1 for tag, i1, i2, _, _ in ops if tag != "equal")
    body, groups = [], difflib.SequenceMatcher(None, a, b, autojunk=False).get_grouped_opcodes(2)

    def line(text: str, sign: str) -> str:
        cls = {"+": " add", "-": " del"}.get(sign, "")
        return f'<span class="dl{cls}"><span class="ds">{sign}</span>{highlight(text, "sv") or " "}</span>'
    for group in groups:
        at = b0 + 2 + group[0][3]
        title = next((m.group(1) for k in range(group[0][3] + 3, -1, -1) if k < len(b) and (m := re.match(r"\s*// ─+ (\S.*?) ─+", b[k]))), "模块的参数和端口")
        body.append(f'<span class="dl cut">第 {at} 行起　{escape(title.replace("【trap】", ""))}</span>')
        for tag, i1, i2, j1, j2 in group:
            if tag == "equal":
                body += [line(t, " ") for t in b[j1:j2]]
                continue
            body += [line(t, "-") for t in a[i1:i2]] + [line(t, "+") for t in b[j1:j2]]
    if "kept" in kw and not int(kw["kept"]) <= 100 * kept / len(a):
        raise GenError(f"trap_diff：core_pipe 的 {len(a)} 行里只有 {kept} 行原样保留")
    pg.stats["code"] += 1
    css = ("<style>.code pre{font-size:12.9px}.tdiff .dl{display:block;min-width:max-content}.tdiff .ds{display:inline-block;width:1.4em;color:var(--ink3);user-select:none}"
           ".tdiff .add{background:color-mix(in srgb,var(--mem) 13%,transparent)}.tdiff .del{background:color-mix(in srgb,var(--hot) 11%,transparent)}"
           ".tdiff .cut{color:var(--ink3);background:var(--paper2);margin:7px 0 2px;font-size:12.4px}.tdiff pre{max-height:640px;overflow:auto}</style>")
    bar = '<div class="bar"><span class="file">core_pipe.sv → core_trap.sv</span><span class="lang">SystemVerilog</span></div>'
    return (f'{css}<details class="fold filefold tdiff"><summary><span class="tag">对照</span>{markup.inline(cap, pg)}'
            f'<small>加了 {added} 行，去掉 {gone} 行，{kept} 行没有动</small></summary><div class="in"><div class="code">{bar}<pre><code>{"".join(body)}</code></pre></div></div></details>')


# ─────────────────────────── 错误与防线 ───────────────────────────
@gen("trap_matrix")
def trap_matrix(pg, pos, kw, cap):
    scope = [f"{LAB}/{x}" for x in ("matrix.py", "csr.sv", "core_trap.sv", "fv_trap.sv", "bugs/*.sv")] + ["cpu/common", "cpu/tb", "cpu/tests/course"]
    scope += [f"tools/{n}.py" for n in ("rvasm", "rvsim", "rvgen", "rvcheck", "rvtests")]
    d = json.loads(measured("make -s matrix MATRIXFLAGS=--json", scope, timeout=14400).splitlines()[-1])
    names, rows = d["checks"], d["rows"]
    if any(c["caught"] for c in rows[0]["cells"].values()):
        raise GenError("trap_matrix：没有改坏的处理器也有一道没通过")
    caught = {r["no"]: [c for c in names if r["cells"][c]["caught"]] for r in rows[1:]}
    for item in filter(None, kw.get("must", "").split(";")):                 # "T8=mi,fvirq"：正文说这一行正好被这几道抓到
        no, _, want = item.partition("=")
        if sorted(caught[no]) != sorted(filter(None, want.split(","))):
            raise GenError(f"trap_matrix：正文说 {no} 被 {want or '谁也没有'} 抓到，实测是 {caught[no]}")
    for item in filter(None, kw.get("total", "").split(";")):                # "ui=0;irq=9"：每一道一共抓到几个
        c, _, n = item.partition("=")
        got = sum(c in v for v in caught.values())
        if got != int(n):
            raise GenError(f"trap_matrix：正文说 {c} 抓到 {n} 个，实测 {got} 个")
    if not all(caught.values()):
        raise GenError(f"trap_matrix：有的错误谁也没抓到：{caught}")
    out = []
    for r in rows[1:]:
        cells = [f'<b>{r["no"]}</b>　{markup.inline(r["what"], pg)}']
        for c in names:
            x = r["cells"][c]
            cells.append(f'<span class="yes">✓</span><br><small>{markup.inline(x["how"], pg)}</small>' if x["caught"] else '<span style="color:var(--ink3)">·</span>')
        out.append(cells)
    out.append(["<b>一共抓到</b>"] + [f"<b>{sum(c in v for v in caught.values())}</b> / {len(caught)}" for c in names])
    head = ["错在哪里"] + [f'<span style="white-space:normal;display:inline-block;min-width:4.6em">{markup.inline(t, pg)}</span>' for t in names.values()]
    css = "<style>.tmat td{padding:6px 7px;font-size:13.4px;line-height:1.5}.tmat th{padding:6px 7px;font-size:12.4px;line-height:1.45}.tmat small{font-size:11.4px;color:var(--ink3)}.tmat td:first-child{min-width:15.5em}</style>"
    return css + table(head, out, align="." + "c" * len(names), cls="tmat") + (f'<p class="runcap">{markup.inline(cap, pg)}</p>' if cap else "")


# ─────────────────────────── 代价 ───────────────────────────
PARTS = [("regfile", "寄存器堆"), ("own", "级间寄存器、控制"), ("csr", "CSR 单元"), ("exec", "ALU、译码、访存对齐")]


@gen("trap_cost")
def trap_cost(pg, pos, kw, cap):
    got = {}
    for core, folder, own in (("core_pipe", "cpu/pipe", ["cpu/pipe/core_pipe.sv"]), ("core_trap", LAB, [f"{LAB}/core_trap.sv", f"{LAB}/csr.sv"])):
        scope = own + ["cpu/common", "cpu/tb/area.py", "cpu/tb/depth_top.sv", "cpu/tb/fpga.py", "tools/ltpsum.py"]
        rows = {r["module"]: r for r in json.loads(measured("make -s area JSON=1", scope, cwd=folder).splitlines()[-1])}
        path = measured("make -s depth", scope, cwd=folder)
        fpga = measured("make -s fpga-ecp5", scope, cwd=folder)
        seeds = [float(x) for x in re.search(r"个种子：(.*?)）", fpga).group(1).split("、")]
        got[core] = {"regfile": rows["regfile"]["transistors"], "own": rows[core]["transistors"], "csr": rows.get("csr", {"transistors": 0})["transistors"],
                     "exec": sum(rows[m]["transistors"] for m in ("alu", "decoder", "lsu")), "ff": sum(r["ff"] for r in rows.values()),
                     "depth": int(re.search(r"最长的组合路径：(\d+) 级门", path).group(1)), "lut": int(re.search(r"查找表 (\d+)", fpga).group(1)), "mhz": seeds}
    tot = {c: sum(v[k] for k, _ in PARTS) for c, v in got.items()}
    more = 100 * (tot["core_trap"] / tot["core_pipe"] - 1)
    if round(more) != int(kw["more"]):
        raise GenError(f"trap_cost：正文说多 {kw['more']}%，实测 {more:.1f}%")
    a, b = got["core_pipe"], got["core_trap"]
    if [a["depth"], b["depth"]] != [int(x) for x in kw["depth"].split(",")]:
        raise GenError(f"trap_cost：正文说路径深 {kw['depth']}，实测 {a['depth']}、{b['depth']}")
    if max(min(a["mhz"]), min(b["mhz"])) > min(max(a["mhz"]), max(b["mhz"])):
        raise GenError(f"trap_cost：正文说两颗核的最高频率分不出高下，实测 {a['mhz']} 和 {b['mhz']} 没有重叠")
    c = chart.stack_hbar([(core, [got[core][k] / 1000 for k, _ in PARTS]) for core in got], [zh for _, zh in PARTS],
                         title="两颗核的晶体管数（估计，不算连线）", unit=" 千个", digits=1, w=720, bar=24, gap=14)
    rows = [[zh] + [f"{got[core][k]:,}" if got[core][k] else "–" for core in got] for k, zh in PARTS]
    rows += [["合计"] + [f"{tot[core]:,}" for core in got], ["触发器"] + [f"{got[core]['ff']:,}" for core in got], ["最长的组合路径"] + [f"{got[core]['depth']} 级门" for core in got],
             ["ECP5 上的查找表"] + [f"{got[core]['lut']:,}" for core in got], ["ECP5 上的最高频率，三个种子"] + ["、".join(f"{x:.1f}" for x in got[core]["mhz"]) + " MHz" for core in got]]
    return chart_figure(pg, [c], cap, ["", *map(code, got)], rows, ident="trap_cost")


# ─────────────────────────── 分步演示的数据 ───────────────────────────
@gen("trap_steps")
def trap_steps(pg, pos, kw, cap):
    out = measured("make -s steps STEPFLAGS=--json", CORE + [f"{LAB}/steps.py", "tools/rvasm.py", "tools/rvsim.py"] + [f"{LAB}/prog/{p}.s" for p in ("ecall", "illegal", "misalign", "timer")])
    return data_block("trap-steps", json.loads(out.splitlines()[-1]))

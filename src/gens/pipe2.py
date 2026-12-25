"""《五级流水（下）》（pipe2）的数据图、表和部件数据。数据全部来自 cpu/pipe 里的 make 目标，图里不写手抄的数。

三颗核在各张图里的颜色固定：五级流水、多周期、单周期，依次是第 1、2、3 个系列。
"""
import json

import chart
from figlib import Fig
from genlib import chart_figure, code, data_block, escape, gen, run, table
from gens.pipe1 import LAB, ROLE, STAGES, drawn, short, spacetime, view

CORES = (("pipe", "五级流水"), ("multi", "多周期"), ("single", "单周期"))


def last_json(res):
    """命令输出里最后一行 JSON。"""
    return json.loads([t for t in res.out.split("\n") if t.startswith(("{", "["))][-1])


@gen("pipe2_view")
def pipe2_view(pg, pos, kw, cap):
    """时空图，用法同 pipe1_view。金色箭头是 forwarding，橙色箭头是寄存器堆的先写后读。"""
    d = view(kw["prog"], kw.get("flags", ""))
    if "brid" in kw.get("flags", ""):                                          # 分支在 ID 判定：前一个周期就要用操作数，那时给它值的那条还在 MEM
        for o in (o for r in d["rows"] if r["text"].startswith(("b", "jalr")) for o in r["ops"] if o["from"] == "WB"):
            o["t"] -= 1
    t0, t1 = int(kw.get("t0", 1)), int(kw.get("t1", 0)) or d["cycles"]
    given = any(t0 < o["t"] <= t1 and o["from"] != "RF" for r in d["rows"] for o in r["ops"])       # 有箭头要画，行距放大
    f = spacetime(d, t0, t1, kw.get("reads", ""), ops=kw.get("ops", "1") != "0", pitch=37 if given else 30)
    return drawn(pg, f, "pipe2_view", cap, kw.get("id", f"view_{kw['prog']}"), f"make pipe-{kw['prog']}")


@gen("pipe2_snap")
def pipe2_snap(pg, pos, kw, cap):
    """连着几个周期的快照：五段里各是谁，时钟沿到来时谁往前走、谁不动、谁被作废。@gen pipe2_snap prog=hz_load t=7-9"""
    d = view(kw["prog"], kw.get("flags", ""))
    t0, t1 = map(int, kw["t"].split("-"))
    x0, w, gap, rh = 118, 128, 18, 92
    f = Fig(860, 34 + (t1 - t0 + 1) * rh - 14)
    for k, s in enumerate(STAGES):
        f.text(x0 + k * (w + gap) + w / 2, 12, s, 13, f"t-{ROLE[s]}", weight=700)
    where = {}
    for i, t in enumerate(range(t0, t1 + 1)):
        y = 30 + i * rh
        f.text(6, y + 21, f"第 {t} 个周期", 13, weight=650, anchor="start")
        tag = "stall = 1" if t in d["stalls"] else "redirect = 1" if t in d["redirects"] else ""
        if tag:
            f.text(6, y + 40, tag, 11.5, "t-hot", anchor="start", mono=True, weight=700)
        for k, s in enumerate(STAGES):
            x = x0 + k * (w + gap)
            row = next((r for r in d["rows"] if r["stages"].get(t) == s), None)
            if row is None:
                f.rect(x, y, w, 42, "b-none s-io", 7, 'stroke-width="1.3" stroke-dasharray="5 4"')
                f.text(x + w / 2, y + 21, "bubble", 12, "f-dim", mono=True)
                continue
            f.rect(x, y, w, 42, f"f-{ROLE[s]}", 7, 'stroke-width="1.5"' + (' opacity=".5"' if row["killed"] == t else ""))
            name = short(row["text"])
            f.text(x + w / 2, y + 21, name, 11.5, "f-ink", mono=name.isascii(), weight=650)
            if row["killed"] == t:
                f.raw(f'<path d="M{x + 10:g},{y + 8:g} L{x + w - 10:g},{y + 34:g} M{x + w - 10:g},{y + 8:g} L{x + 10:g},{y + 34:g}" class="b-none s-hot" stroke-width="1.8"/>')
            old = where.get((id(row), t - 1))
            if old is not None:                                                # 从上一个周期的位置画过来
                stay = old == k
                f.wire((x0 + old * (w + gap) + w / 2 + (0 if stay else 26), y - rh + 43), "to", x + w / 2 - (0 if stay else 26), y - 2,
                       role="hot" if stay else "io", width=2 if stay else 1.4, dash=stay)
                if stay:
                    f.text(x + w / 2 + 12, y - 24, "不动", 11.5, "t-hot", anchor="start", weight=650)
            where[id(row), t] = k
        for r in d["rows"]:                                                    # forwarding：同一个周期里从 MEM / WB 送到 EX
            for o in r["ops"]:
                if o["t"] == t and o["from"] in ("MEM", "WB"):
                    a, b = STAGES.index(o["from"]), STAGES.index("EX")
                    f.wire((x0 + a * (w + gap) + w / 2, y + 42), "v", y + 54, "h", x0 + b * (w + gap) + w / 2, "v", y + 44, role="gold", width=2.2)
                    f.text(x0 + (a + b) / 2 * (w + gap) + w / 2, y + 64, "forwarding", 11.5, "t-gold", weight=650)
    return drawn(pg, f, "pipe2_snap", cap, kw.get("id", f"snap_{kw['prog']}"), f"make pipe-{kw['prog']}")


# ─────────────────────────── 错误 × 防线 ───────────────────────────
SHORT = {"run": "示例程序<br>比停机状态", "official": "官方测试<br>程序自判", "cosim": "示例程序<br>逐条对照", "random": "随机 20 个<br>逐条对照", "fv": "形式验证", "inv": "不变量",
         "perf": "账本"}


@gen("pipe2_bugs")
def pipe2_bugs(pg, pos, kw, cap):
    d = last_json(run("make -s matrix MATRIXFLAGS=--json", LAB, timeout=7200))
    names = list(d["checks"])
    small = lambda s: f'<br><span style="font-size:12px;color:var(--ink3);white-space:nowrap">{s}</span>'       # noqa: E731
    out, missed = [], {}
    for r in d["rows"]:
        slow = r["no"].startswith("S")
        cells = []
        for c in names:
            x = r["cells"][c]
            how = pg_code(x["how"]).replace(" 第 ", "<br>第 ").replace(" 停机时", "<br>停机时").replace("不过：", "不过<br>")      # 折成两行，表才放得进版心
            if x["caught"]:
                cells.append(f'<b style="color:var(--mem)">✓</b>' + small(how))
            elif slow and c != "perf":
                cells.append('<span style="color:var(--ink3)">–</span>' + small("功能没错"))
            else:
                cells.append('<b style="color:var(--hot)">漏掉</b>')
                missed.setdefault(r["no"], []).append(c)
        out.append([f"<b>{r['no']}</b>", pg_code(r["what"]), *cells])
    # 正文里说的话，这里核对一遍
    if missed.get("G") != ["run", "official", "cosim", "random", "inv", "perf"] or missed.get("J") != ["official"]:
        return pg.error(f"pipe2_bugs：G 漏在 {missed.get('G')}，J 漏在 {missed.get('J')}，和正文的说法对不上")
    if [no for no, cs in missed.items() if "inv" in cs] != ["A", "B", "D", "E", "G"]:
        return pg.error(f"pipe2_bugs：不变量漏掉的是 {[no for no, cs in missed.items() if 'inv' in cs]}，正文说是 A、B、D、E、G")
    return (table(["", "只改坏了一处", *(SHORT[c] for c in names)], out, align="..ccccccc", cls="small")
            + '<p class="runcap">来自 <code>make matrix</code>：每一格都真的跑了一遍，小字是抓到它的那个程序、种子或断言。</p>')


def pg_code(s: str) -> str:
    """把反引号里的字变成 code。"""
    parts = s.split("`")
    return "".join(code(t) if k % 2 else t for k, t in enumerate(parts))


# ─────────────────────────── 波形特征 ───────────────────────────
SIGNS = (("F", "stallpc", "arrsum", 7, "stall 时 PC 没有停", "跳过了一条"),
         ("H", "nobubble", "arrsum", 7, "stall 时没有塞 bubble", "同一条连着两次"),
         ("C", "flush1", "hz_branch", 8, "flush 只清了 IF/ID", "错路上的一条进来了"))


@gen("pipe2_sign")
def pipe2_sign(pg, pos, kw, cap):
    """EX 段里依次是谁：每组上面一行是正确的处理器，下面一行是改坏的。直接读观察口记下来的流水线记录。"""
    n, x0, cw, rh = 5, 236, 92, 30
    f = Fig(860, 26 + len(SIGNS) * 92 - 14)
    for g, (no, bug, prog, t0, what, sign) in enumerate(SIGNS):
        names = {int(r["pc"]): " ".join(short(r["text"]).replace(",", "").split()[:2]) for r in view(prog)["rows"]}
        lanes = []
        for flags in ("", f" BUG=core_pipe__{bug}"):
            log = run(f"make -s pipe-{prog}{flags}", LAB, ok=None, save=[f"build/{prog}.pipe"]).files[f"build/{prog}.pipe"].read_text(encoding="utf-8")
            ex = {}
            for t in (line.split() for line in log.split("\n") if line):
                k = t.index("EX")
                ex[int(t[0])] = int(t[k + 2], 16) if t[k + 1] == "1" else None
            lanes.append([ex.get(t) for t in range(t0, t0 + n)])
        good, bad = lanes
        ran = [pc for pc in bad if pc is not None]
        told = {"F": len(set(good) - {None}) >= 3 and any(pc not in ran for pc in good if pc is not None), "H": any(a == b is not None for a, b in zip(bad, bad[1:])),
                "C": any(pc is not None and pc not in good for pc in bad)}[no]
        if not told or good == bad:
            return pg.error(f"pipe2_sign：错误 {no} 的记录 {bad} 和正确的 {good}，看不出“{sign}”")
        y = 26 + g * 92
        f.text(6, y + 14, f"错误 {no}", 13.5, "t-hot", anchor="start", weight=700)
        f.text(6, y + 36, what, 12, "f-ink2", anchor="start")
        for k in range(n):
            f.text(x0 + (k + .5) * cw, y - 12, str(t0 + k), 11.5, "f-ink2", mono=True)
        f.text(x0 - 12, y - 12, "周期", 11, "f-dim", anchor="end")
        for row, (lane, name) in enumerate(((good, "正确"), (bad, "改坏"))):
            yy = y + row * rh
            f.text(x0 - 12, yy + rh / 2 - 2, name, 12, "f-ink" if row == 0 else "t-hot", anchor="end", weight=600)
            for k, pc in enumerate(lane):
                x = x0 + k * cw
                odd = row == 1 and pc is not None and pc != good[k]
                if pc is None:
                    f.rect(x + 2, yy, cw - 4, rh - 4, "b-none s-io", 5, 'stroke-width="1.2" stroke-dasharray="4 3"')
                    f.text(x + cw / 2, yy + rh / 2 - 2, "bubble", 11, "f-dim", mono=True)
                else:
                    f.rect(x + 2, yy, cw - 4, rh - 4, "f-hot" if odd else "f-comb", 5, 'stroke-width="1.5"')
                    f.text(x + cw / 2, yy + rh / 2 - 2, names.get(pc, f"{pc:02x}"), 11.5, "t-hot" if odd else "f-ink", mono=True, weight=650)
        f.text(x0 + n * cw + 14, y + rh * 1.5 - 2, sign, 12.5, "t-hot", anchor="start", weight=650)
    return drawn(pg, f, "pipe2_sign", cap, "signs_fig", "make pipe-arrsum、pipe-hz_branch 的记录")


# ─────────────────────────── 覆盖 ───────────────────────────
@gen("pipe2_cover")
def pipe2_cover(pg, pos, kw, cap):
    d = last_json(run("make -s cover COVERFLAGS=--json", LAB))
    groups = list(d["counts"])
    events = list(d["counts"][groups[0]])
    rows = []
    for e in events:
        ns = [d["counts"][g][e] for g in groups]
        rows.append([e, *(f'<b style="color:var(--hot)">0</b>' if n == 0 else f"{n:,}" for n in ns)])
    if [d["counts"][g][events[-1]] for g in groups[:3]] != [0, 0, 0] or not d["counts"][groups[3]][events[-1]]:
        return pg.error(f"pipe2_cover：最后一行是 {[d['counts'][g][events[-1]] for g in groups]}，和正文的说法对不上")
    first = [d["counts"][g][events[0]] for g in groups]
    if first[2] != 1876 or d["counts"][groups[0]][events[-2]] != 20:                 # 练习“值不值得切成六段”和正文里用到的数
        return pg.error(f"pipe2_cover：第一行是 {first}，倒数第二行的官方测试是 {d['counts'][groups[0]][events[-2]]}，正文写的是 1876 和 20")
    head = ["指令走到 EX 段时的情形", *(f"{g}<br>{d['groups'][g]} 个程序" for g in groups)]
    return table(head, rows, align=".rrrr") + '<p class="runcap">来自 <code>make cover</code>：在模拟器上按流水线里的位置来数。</p>'


# ─────────────────────────── 账本 ───────────────────────────
@gen("pipe2_cpi")
def pipe2_cpi(pg, pos, kw, cap):
    rows = last_json(run("make -s cpi CPIFLAGS=--json", LAB, timeout=1200))
    skip = {"li", "bytes", "arith", "mem", "indep", "hz_data", "hz_load", "hz_branch"}
    bars, tab = [], []
    for r in rows:
        n = r["insns"]
        if r["cycles"] != n + 4 * r["n"] + r["stalls"] + 2 * r["redirects"]:
            return pg.error(f"pipe2_cpi：{r['name']} 的账对不上")
        tab.append([r["name"], f"{n:,}", f"{r['cycles']:,}", f"{r['stalls']:,}", f"{r['redirects']:,}", f"{r['cycles'] / n:.2f}"])
        if r["name"] not in skip:
            bars.append((r["name"], [1.0, r["stalls"] / n, 2 * r["redirects"] / n, 4 * r["n"] / n]))
    c = chart.stack_hbar(bars, ["每条指令 1 个", "stall", "改向，每次 2 个", "开头填满流水线"], title="平均每条指令用几个周期（CPI）", w=760)
    return chart_figure(pg, [c], cap, ["程序", "指令", "周期", "stall", "改向", "CPI"], tab, ident="pipe2_cpi", src="make cpi")


# ─────────────────────────── 分支提前判定 ───────────────────────────
@gen("pipe2_early")
def pipe2_early(pg, pos, kw, cap):
    """同样的程序，分支在 EX 判定和在 ID 判定，各多花了哪些周期。"""
    progs = "sum fib call sort crc sieve copy official"
    ex, ident = (last_json(run(f'make -s cpi {dut}CPIPROGS="{progs}" CPIFLAGS=--json', LAB, timeout=1200)) for dut in ("", "DUT=alt/core_pipe__brid.sv "))
    rows, fast, slow = [], [], []
    for a, b in zip(ex, ident):
        if a["name"] != b["name"] or a["insns"] != b["insns"] or a["redirects"] != b["redirects"]:
            return pg.error(f"pipe2_early：{a['name']} 两颗核执行的指令不一样")
        d = 100 * (b["cycles"] / a["cycles"] - 1)
        (fast if d < 0 else slow).append(a["name"])
        rows.append([escape(a["name"]), f"{a['redirects']:,}", f"{a['stalls']:,}", f"<b>{a['cycles']:,}</b>", f"{b['stalls']:,}", f"<b>{b['cycles']:,}</b>",
                     f'<b style="color:var(--{"mem" if d < 0 else "hot"})">{"快" if d < 0 else "慢"} {abs(d):.1f}%</b>'])
    if fast != ["fib", "call", "crc", "sieve"] or slow != ["sum", "sort", "copy", "官方测试"]:
        return pg.error(f"pipe2_early：变快的是 {fast}，变慢的是 {slow}，和正文的说法对不上")
    head = ["程序", "改向", "EX 判定：<br>stall", "<br>周期", "ID 判定：<br>stall", "<br>周期", "提前判定"]
    return (table(head, rows, align=".rrrrrr") + '<p class="runcap">来自 <code>make cpi</code> 和 <code>make cpi DUT=alt/core_pipe__brid.sv</code>。'
            "一次改向，EX 判定赔 2 个周期，ID 判定赔 1 个。</p>")


# ─────────────────────────── 快了没有 ───────────────────────────
def speed(what: str, cores: str = "single,multi,pipe") -> dict:
    return last_json(run(f'make -s speed SPEEDFLAGS="{what} --json --cores {cores}"', LAB, timeout=7200))


ZH = {"official": "官方测试"}


@gen("pipe2_time")
def pipe2_time(pg, pos, kw, cap):
    """ECP5 上：每个程序的运行时间，以单周期为 1。"""
    cy, fp = speed("cycles")["cores"], speed("fpga")["cores"]
    mhz = {c: fp[c]["ecp5"]["median"] for c in fp}
    progs = list(cy["single"]["cycles"])
    us = {c: {p: cy[c]["cycles"][p][0] / mhz[c] for p in progs} for c in cy}
    series = [(zh, [us[c][p] / us["single"][p] for p in progs]) for c, zh in CORES if c != "single" and c in us]
    ratio = dict(zip(progs, series[0][1]))
    slower = [p for p in progs if ratio[p] > 1]
    if slower != [p for p in progs if p != "official"]:
        return pg.error(f"pipe2_time：流水线更慢的程序是 {slower}，和正文的说法对不上")
    c = chart.group_col([ZH.get(p, p) for p in progs], series, title="ECP5-25 上跑完同一个程序的时间，单周期 = 1（越短越好）", ref=(1.0, "单周期"), pw=690, h=290, digits=2)
    rows = [[ZH.get(p, p), *(f"{us[k][p]:.2f} µs" for k, _ in CORES if k in us), f"{ratio[p]:.2f}"] for p in progs]
    return chart_figure(pg, [c], cap, ["程序", *(f"{zh}，{mhz[k]:.1f} MHz" for k, zh in CORES if k in us), "流水线 ÷ 单周期"], rows, ident="pipe2_time", src="make speed")


@gen("pipe2_mem")
def pipe2_mem(pg, pos, kw, cap):
    """存储器变大，最高频率怎样变。"""
    d = speed("memsize")["cores"]
    xs = ["64", "256", "1024"]
    series = [(zh, [d[c]["memsize"][x]["median"] for x in xs]) for c, zh in CORES if c in d and "memsize" in d[c]]
    one, five = dict(series)["单周期"], dict(series)["五级流水"]
    if not (one[-1] < one[0] * 0.8 and min(five) > five[0] * 0.9):
        return pg.error(f"pipe2_mem：单周期 {one}，流水线 {five}，和正文的说法对不上")
    c = chart.line_chart(series, xs, title="存储器有多大，最高频率（MHz）", xlabel="存储器有多少个字", pw=430, h=290)
    big = {zh: d[c]["memsize"]["4096"] for c, zh in CORES if c in d}
    if big["单周期"]["fits"] or not big["五级流水"]["fits"]:
        return pg.error(f"pipe2_mem：4096 个字，单周期放得下是 {big['单周期']['fits']}，流水线是 {big['五级流水']['fits']}，和正文的说法对不上")
    rows = [[zh, *(f"{v:.1f}" for v in ys), f"{big[zh]['median']:.1f}" if big[zh]["fits"] else "放不下"] for zh, ys in series]
    return chart_figure(pg, [c], cap, ["MHz，3 颗种子的中位数", *(f"{x} 个字" for x in xs), "4096 个字"], rows, ident="pipe2_mem", src="make speed，memsize")


@gen("pipe2_sky")
def pipe2_sky(pg, pos, kw, cap):
    """sky130 标准单元：存储器读出要多久 → 跑完 sort.s 要多久。"""
    d, cy = speed("sweep")["cores"], speed("cycles")["cores"]
    ts = list(d["single"]["sky130"]["sta"])
    ns = {c: [d[c]["sky130"]["sta"][t]["period"] for t in ts] for c in d}
    series = [(zh, [cy[c]["cycles"]["sort"][0] * p / 1000 for p in ns[c]]) for c, zh in CORES if c in d]
    c = chart.line_chart(series, ts, title="sky130 标准单元：跑完 sort.s 要多少微秒", xlabel="存储器从收到地址到给出数据，纳秒", pw=460, h=300)
    rows = [[f"{t} ns", *(f"{ns[k][i]:.2f} ns" for k, _ in CORES if k in ns), *(f"{ys[i]:.2f} µs" for _, ys in series)] for i, t in enumerate(ts)]
    return chart_figure(pg, [c], cap, ["存储器", *(f"{zh}的周期" for k, zh in CORES if k in ns), *(f"{zh}跑 sort" for zh, _ in series)], rows, ident="pipe2_sky", src="make sweep")


# ─────────────────────────── 部件 pipelab ───────────────────────────
SAY = {"hz_data": ("连着读", "先把 t0 设成 100，再改成 5，后面四条都来读它，距离是 1、2、3、4。"),
       "pl_two": ("连写两次", "t0 连着写了两次，后面马上用：该拿哪一个？"),
       "pl_load": ("取数后用", "取数、加 1、和下一个数比较、存回去。取数后马上用出现了两次。"),
       "pl_loop": ("循环", "1 + 2 + 3。圈尾是一条成立的分支。"),
       "pl_call": ("函数调用", "jal 过去，ret 回来。")}


@gen("pipe2_lab")
def pipe2_lab(pg, pos, kw, cap):
    """部件 pipelab 的数据：5 个短程序 × 8 种开关组合，全部真的仿真过。"""
    d = last_json(run("make -s labdata", LAB, timeout=1200))
    if len(d["progs"]) != len(SAY) or any(len(v) != 8 for v in d["runs"].values()):
        return pg.error("pipe2_lab：组合不全")
    for p in d["progs"]:
        p["name"], p["say"] = SAY[p["id"]]
    return data_block("pipe2-lab", d)

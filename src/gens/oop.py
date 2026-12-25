"""oop 一章的数据图和表：约束的分布、求解的代价、mailbox 的时间线、交叉仓、覆盖洞和漏掉的错误、文件清单、支持情况。
每个数都来自 labs/oop 里的一次运行；时间类的数字取自 cost.json（make cost 写的）。"""
import json
import re

import chart
import markup
import runner
from env import ROOT
from figlib import Fig
from genlib import GenError, chart_figure, code, escape, gen, table

LAB = "labs/oop"


def lab(cmd, *files):
    """运行 labs/oop 里的一条命令；files 是它真正用到的文件，别的文件改了不用重跑。"""
    res = runner.run(cmd, LAB, scope=[f"labs/oop/{f}" for f in files])
    if res.rc:
        raise GenError(f"`{cmd}` 返回 {res.rc}\n{res.out[-1200:]}")
    return res.out


@gen("oop_hist")
def hist(pg, pos, kw, cap):
    out = lab("make -s step-hist PLUS=+data", "steps/hist.sv")
    h = [[0] * 16 for _ in range(4)]
    for k, v, n in re.findall(r"^H (\d) (\d+) (\d+)$", out, re.M):
        h[int(k)][int(v)] = int(n)
    if any(sum(r) != 1000 for r in h):
        raise GenError(f"直方图的数不对：{[sum(r) for r in h]}")
    # 正文说：dist 里 0 占一半左右，4 到 11 一次都没有
    if not 400 < h[1][0] < 520 or any(h[1][4:12]):
        raise GenError(f"dist 的分布和正文说的不符：{h[1]}")
    # 正文说：17 种组合各 58 到 60 次；写了 solve … before，gap 偏向小的数，1 到 4 比 12 到 15 多出一倍左右
    if not all(57 <= n <= 61 for n in h[2][1:]) or not 1.6 < sum(h[3][1:5]) / sum(h[3][12:16]) < 3:
        raise GenError(f"solve … before 前后的分布和正文说的不符：{h[2]} {h[3]}")
    pick = {"dist": (0, 1), "order": (2, 3)}[pos[0]]
    names = ["没有约束", "dist：给取值分配权重", "flag -> gap == 0", "再加 solve flag before gap"]
    notes = ["rand bit [3:0] gap;", "0 := 8，[1:3] := 2，[12:15] :/ 4", "flag 也是随机的", ""]
    top = max(max(h[k]) for k in pick)
    xs = [str(i) for i in range(16)]
    charts = [chart.col_chart(h[k], xs, title=names[k], note=notes[k], xlabel="gap", unit=" 次", pw=330, h=226, vmax=top, stub=False) for k in pick]
    return chart_figure(pg, charts, cap, ["gap", *[names[k] for k in pick]], [[x, *[str(h[k][i]) for k in pick]] for i, x in enumerate(xs)], ident=f"oop_hist_{pos[0]}")


@gen("oop_cost")
def cost(pg, pos, kw, cap):
    d = json.loads((ROOT / LAB / "cost.json").read_text(encoding="utf-8"))
    rows = d["rows"]
    free, post, first = rows[0][1], rows[1][1], rows[2][1]
    # 正文说：不求解的每次零点几微秒，求解的贵几千倍，yices 更快
    if not (free < 5e-6 and post < 5e-6 and 700 < first / post < 30000):
        raise GenError(f"求解的代价和正文说的不符：{rows}，请看 labs/oop/cost.json")

    def show(s):
        return f"{s * 1e6:.2f} 微秒" if s < 1e-4 else f"{s * 1e3:.2f} 毫秒"
    body = [[escape(name) if "(" not in name else code(name), *[show(max(s, 0)) for s in vals]] for name, *vals in rows]
    note = '<p class="tblnote">量的时候别的程序在抢 CPU，求解器那几格只能看量级。</p>' if d["crowded"] > 1.25 else ""
    return table(["randomize() 一次", *[escape(s) for s in d["solvers"]]], body, ".rr") + note


@gen("oop_boxline")
def boxline(pg, pos, kw, cap):
    out = lab("make -s step-mailbox", "steps/mailbox.sv")
    puts = [(int(t), int(i)) for t, i in re.findall(r"^ *(\d+) ns  放进第 (\d+) 件$", out, re.M)]
    gets = [(int(t), int(i)) for t, i in re.findall(r"^ *(\d+) ns +取出 (\d+)$", out, re.M)]
    if len(puts) != 5 or [i for _, i in gets] != [0, 1, 2, 3, 4]:
        raise GenError(f"mailbox 的输出认不出来：\n{out}")
    f = Fig(840, 196)
    x0, k = 150, 11.8

    def X(t):
        return x0 + t * k
    f.text(x0 - 26, 36, "producer 放", 13, "f-ink", anchor="end", weight=650)
    f.text(x0 - 26, 92, "mailbox 里", 13, "f-ink", anchor="end", weight=650)
    f.text(x0 - 26, 148, "consumer 取", 13, "f-ink", anchor="end", weight=650)
    seen: dict[int, int] = {}
    for t, i in puts:
        n = seen[t] = seen.get(t, 0) + 1
        b = f.box(X(t) + (n - 1) * 40 - 15, 20, 30, 30, str(i), role="ctl", size=14, mono=True, rx=15)
        f.wire((b.cx, 52), "v", 74, role="ctl", width=1.8)
    events = sorted({t for t, _ in puts} | {t for t, _ in gets}) + [56]
    for a, b in zip(events, events[1:]):
        inside = [i for t, i in puts if t <= a and i not in [g for u, g in gets if u <= a]]
        for j in range(2):
            on = j < len(inside)
            f.raw(f'<rect x="{X(a) + 2:g}" y="{76 + j * 17}" width="{(b - a) * k - 4:g}" height="15" rx="4" class="f-{"mem" if on else "paper"}" stroke-width="1"/>')
            if on:
                f.text((X(a) + X(b)) / 2, 83.5 + j * 17, str(inside[j]), 11.5, "f-ink", mono=True, weight=650)
    for t, i in gets:
        f.wire((X(t), 111), "v", 132, role="data", width=1.8)
        f.box(X(t) - 15, 133, 30, 30, str(i), role="data", size=14, mono=True, rx=15)
        f.text(X(t), 178, f"{t} ns", 11.5, "f-ink2", mono=True)
    f.text(X(0), 178, "0 ns", 11.5, "f-ink2", mono=True)
    for m in f.lint():
        raise GenError(f"oop_boxline：{m}")
    return markup.figure(pg, f.svg(), cap, cls="", ident="oop_boxline", src="取自 make step-mailbox 的输出")


@gen("oop_crossgrid")
def crossgrid(pg, pos, kw, cap):
    out = lab("make -s cov", "tb", "fifo.sv", "covlist.py")
    n = {(p, b): int(c) for p, block in re.findall(r"^cg\.(level_in|level_out|in_out)  .*\n((?:    .*\n?)+)", out, re.M) for b, c in re.findall(r"<(.+?)> +(\d+)", block)}
    if len(n) != 8 + 7 + 9:
        raise GenError(f"交叉仓的个数不对：{len(n)}\n{out[-1500:]}")
    lv, ci, co = ["empty", "low", "high", "full"], ["idle", "push", "blocked"], ["idle", "pop", "held"]
    f = Fig(840, 206)
    for g, (title, name, rows, cols) in enumerate((("cp_level × cp_in", "level_in", lv, ci), ("cp_level × cp_out", "level_out", lv, co), ("cp_in × cp_out", "in_out", ci, co))):
        x, y = 14 + g * 278, 48
        f.text(x + 134, 16, title, 13.5, "f-ink", weight=700, mono=True)
        for j, c in enumerate(cols):
            f.text(x + 66 + j * 67 + 33, 38, c, 12, "f-ink2", mono=True)
        for i, r in enumerate(rows):
            f.text(x + 60, y + i * 34 + 16, r, 12, "f-ink2", anchor="end", mono=True)
            for j, c in enumerate(cols):
                v = n.get((name, f"{r},{c}"))
                role, txt = ("io", "不可能") if v is None else ("hot", "0") if v == 0 else ("mem", str(v))
                f.box(x + 66 + j * 67 + 1, y + i * 34, 65, 31, txt, role=role, size=12.5, rx=5, weight=600, dash=v is None)
    if n[("in_out", "blocked,idle")] != 0:
        raise GenError("blocked,idle 居然出现了")
    for m in f.lint():
        raise GenError(f"oop_crossgrid：{m}")
    return markup.figure(pg, f.svg(), cap, cls="", ident="oop_crossgrid", src="取自 make cov 的输出")


def _holes():
    out = lab("make -s holes PLUS=+why", "tb", "fifo.sv", "bugs", "covlist.py", "holes.py")
    rows = [tuple(map(int, r)) for r in re.findall(r"^ +(\d+) +(\d+) +(\d+) +(\d+)$", out, re.M)]
    pairs = re.findall(r"^  (.+?)，错误 ([A-F]) +(\d+) / (\d+) +(\d+) / (\d+)$", out, re.M)
    if sum(r[1] for r in rows) != 60 or len(pairs) != 3:
        raise GenError(f"make holes 的输出认不出来：\n{out[-1500:]}")
    return rows, pairs


@gen("oop_holes")
def holes(pg, pos, kw, cap):
    rows, _ = _holes()
    groups = [("30 个以下", lambda h: h <= 30), ("31 到 38 个", lambda h: 31 <= h <= 38), ("39 个", lambda h: h == 39), ("40 个，全满", lambda h: h == 40)]
    good = [sum(r[2] for r in rows if t(r[0])) for _, t in groups]
    bad = [sum(r[3] for r in rows if t(r[0])) for _, t in groups]
    # 正文说：全满的那些次一次没漏；38 个以下的没有一次抓全
    if bad[3] or good[0] or good[1] or good[3] < 20:
        raise GenError(f"覆盖和漏掉的关系和正文说的不符：{good} {bad}")
    names = [n for n, _ in groups]
    svg = chart.group_col(names, [("六个错误全部抓住", good), ("漏掉一个以上", bad)], title="60 次运行，按碰到了几个仓分成四组", unit=" 次", xlabel="这一次碰到了几个仓（一共 40 个）", pw=560, h=270)
    return chart_figure(pg, [svg], cap, ["碰到几个仓", "运行了几次", "全部抓住", "漏掉一个以上"], [[names[i], str(good[i] + bad[i]), str(good[i]), str(bad[i])] for i in range(4)], ident="oop_holes")


@gen("oop_pairs")
def pairs(pg, pos, kw, cap):
    _, got = _holes()
    rows = [[escape(what), f"错误 {no}", f"{a} 次", f"{b} 次", f"{c} 次", f"{d} 次"] for what, no, a, b, c, d in got]
    return table(["覆盖表里的这个仓", "对应的错误", "仓碰到了，抓住", "仓碰到了，漏掉", "仓空着，抓住", "仓空着，漏掉"], rows, "..rrrr")


FILES = [("txn.svh", "一笔 transaction，和它的两个子类"), ("scene.svh", "接下来一段流量快还是慢，约束写在这里"), ("generator.svh", "产生 transaction，放进 mailbox"),
         ("driver.svh", "两个 driver：一笔变成几个周期的信号"), ("monitor.svh", "看信号，说出写进了什么、读出了什么"), ("scoreboard.svh", "进去的和出来的逐个对"),
         ("coverage.svh", "三个 covergroup，一共 41 个仓"), ("env.svh", "把上面几样造出来、接好、一起启动"), ("tests.svh", "三个测试，差别只在蓝图"),
         ("fifo_if.sv", "interface 和两个 clocking 块"), ("fifo_pkg.sv", "把所有 class 收进一个 package"), ("tb_class.sv", "顶层：时钟、DUT、按名字挑测试")]


@gen("oop_files")
def files(pg, pos, kw, cap):
    rows, total = [], 0
    for name, what in FILES:
        p = ROOT / LAB / "tb" / name
        text = p.read_text(encoding="utf-8")
        n = sum(1 for ln in text.split("\n") if re.sub(r"//.*", "", ln).strip())
        total += n
        rows.append([f"{code('tb/' + name)}", str(n), escape(what)])
    have = {p.name for p in (ROOT / LAB / "tb").iterdir() if p.is_file()}
    if have != {n for n, _ in FILES}:
        raise GenError(f"tb/ 里的文件和清单不一致：{have ^ {n for n, _ in FILES}}")
    rows.append(["<b>合计</b>", f"<b>{total}</b>", ""])
    return table(["文件", "行数", "只管这一件事"], rows, ".r.")


@gen("oop_worth")
def worth(pg, pos, kw, cap):
    d = json.loads((ROOT / "labs/cocotb/compare/compare.json").read_text(encoding="utf-8"))
    t = d["time"]
    busy = any(t[m]["run10000"]["wall"] > 1.25 * t[m]["run10000"]["cpu"] for m in ("plain", "cocotb"))      # 这两样从头到尾只有一个进程：实际时间比 CPU 时间长得多，就是有别的程序在抢
    key, what = ("cpu", "CPU 时间") if busy else ("wall", "实际时间")
    caught = {m: sum(1 for no in "ABCDEF" if None not in d["bugs"][m][no]) for m in ("plain", "class")}
    if caught != {"plain": 6, "class": 6} or not d["loc"]["class"] > 2 * d["loc"]["plain"]:
        raise GenError(f"两种写法的对照和正文说的不符：{caught} {d['loc']}")
    rows = [["代码行数（不算注释）", *[str(d["loc"][m]) for m in ("plain", "class")]],
            ["仿真器", "Icarus", "Verilator"],
            [f"编译（{what}）", *[f"{t[m]['build'][key]:.2f} 秒" for m in ("plain", "class")]],
            [f"跑一万笔（{what}）", *[f"{t[m]['run10000'][key]:.2f} 秒" for m in ("plain", "class")]],
            ["六个错误（十个种子，每次 2000 笔）", "每次都全部抓住", "每次都全部抓住"]]
    note = '<p class="tblnote">量的时候别的程序在抢 CPU，所以列的是 CPU 时间，求解器 z3 用掉的不在里面。</p>' if busy else ""
    return table(["", "一个 module 写到底", "分层的 class"], rows, ".rr") + note


SUPPORT = ["c_basic", "c_inherit", "c_static", "c_param", "c_virtual", "c_copy", "c_vif", "p_clocking", "p_mailbox", "p_semaphore", "p_event", "p_fork_any", "r_constraint", "v_bins", "v_cross"]


@gen("oop_support")
def support(pg, pos, kw, cap):
    d = json.loads((ROOT / "labs/sv_features/matrix.json").read_text(encoding="utf-8"))
    f = {x["id"]: x for x in d["features"]}
    mark = {"ok": '<span class="yes">✓</span>', "reject": '<span class="no">✗</span>'}
    rows = []
    for k in SUPPORT:
        r = f[k]["results"]
        rows.append([escape(f[k]["title"]), *[mark[r[t]["status"]] for t in ("iverilog", "verilator")]])
    # 正文说：class、随机、覆盖组三组，Verilator 全部通过；Icarus 一个随机约束、一个覆盖组都没有
    for g, n in (("c", 13), ("r", 21), ("v", 14)):
        mine = [x for x in d["features"] if x["group"] == g]
        if len(mine) != n or any(x["results"]["verilator"]["status"] != "ok" for x in mine):
            raise GenError(f"支持表和正文说的不符：{g} 组")
    if any(f[k]["results"]["iverilog"]["status"] == "ok" for k in f if f[k]["group"] == "v" or (f[k]["group"] == "r" and "urandom" not in k)):
        raise GenError("Icarus 的支持情况变了，正文要改")
    return table(["写法", "Icarus", "Verilator"], rows, ".cc")

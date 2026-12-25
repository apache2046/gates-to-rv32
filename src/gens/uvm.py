"""uvm 一章的数据图和表：三方握手的时间线、谁抓住了谁、随机测试换种子、规模对照。每个数都来自 labs/uvm 里的一次运行。"""
import json
import re

import chart
import markup
import runner
from env import ROOT
from figlib import Fig
from genlib import GenError, chart_figure, code, escape, gen, table

LAB = "labs/uvm"
TMR = ["labs/uvm/reg", "labs/uvm/tmr.sv", "labs/uvm/bugs", "labs/uvm/tb/verdict.svh", "labs/uvm/hunt.py"]


def lab(cmd, scope):
    res = runner.run(cmd, LAB, scope=scope)
    if res.rc:
        raise GenError(f"`{cmd}` 返回 {res.rc}\n{res.out[-1200:]}")
    return res.out


@gen("uvm_handshake")
def handshake(pg, pos, kw, cap):
    out = lab("make -s step-seq", ["labs/uvm/steps", "labs/uvm/tb/verdict.svh"])
    at = {(who, n, what): int(t) for t, who, n, what in re.findall(r"^ +(\d+) +(sequence|driver) +(?:第 |开始做第 |做完第 )(\d) 件(?:：)?(.*)$", out, re.M) if who == "sequence"}
    begin = {int(n): int(t) for t, n in re.findall(r"^ +(\d+) +driver  开始做第 (\d) 件$", out, re.M)}
    end = {int(n): int(t) for t, n in re.findall(r"^ +(\d+) +driver  做完第 (\d) 件$", out, re.M)}
    ask = {n: at[("sequence", str(n), "排队")] for n in (1, 2)}
    got = {n: at[("sequence", str(n), "轮到了，填好内容")] for n in (1, 2)}
    fin = {n: at[("sequence", str(n), "确认做完")] for n in (1, 2)}
    if (ask, got, begin, end, fin) != ({1: 0, 2: 15}, {1: 5, 2: 15}, {1: 5, 2: 15}, {1: 15, 2: 35}, {1: 15, 2: 35}):
        raise GenError(f"握手的时刻变了：{ask} {got} {begin} {end} {fin}")
    f = Fig(840, 232)
    x0, k = 132, 19.0

    def X(t):
        return x0 + t * k
    f.text(x0 - 16, 62, "sequence", 13.5, "f-ink", anchor="end", weight=700, mono=True)
    f.text(x0 - 16, 142, "driver", 13.5, "f-ink", anchor="end", weight=700, mono=True)

    def bar(a, b, y, s, role):
        f.raw(f'<rect x="{X(a) + 1:g}" y="{y}" width="{(b - a) * k - 2:g}" height="32" rx="6" class="f-{role}" stroke-width="1.3"/>')
        f.text((X(a) + X(b)) / 2, y + 16, s, 12.3, "f-ink", weight=600)
    bar(0, 5, 46, "等人来要", "io")
    bar(5, 15, 46, "等它做完", "io")
    bar(15, 35, 46, "等它做完", "io")
    bar(0, 5, 126, "忙别的", "io")
    bar(5, 15, 126, "做第 1 件，10 ns", "ctl")
    bar(15, 35, 126, "做第 2 件，20 ns", "ctl")
    for t, s, dx, an in ((5, "填好内容", 6, "start"), (15, "确认做完，填好下一件", 6, "start"), (35, "跑完了", -6, "end")):
        f.text(X(t) + dx, 30, s, 12, "t-ctl", anchor=an, weight=650)
    f.text(X(0) + 4, 30, "start_item", 11.5, "f-ink2", anchor="start", mono=True)
    f.wire((X(5) + 8, 79), "v", 124, role="ctl", width=2)
    f.text(X(5) + 14, 102, "finish_item：交过去", 12, "t-ctl", anchor="start")
    f.wire((X(15) - 8, 125), "v", 80, role="data", width=2)
    f.wire((X(35) - 8, 125), "v", 80, role="data", width=2)
    f.text(X(35) - 14, 102, "item_done：做完了", 12, "t-data", anchor="end")
    for t in (0, 5, 15, 35):
        f.line(X(t), 172, X(t), 178, role="io", width=1.4)
        f.text(X(t), 190, f"{t} ns", 11.5, "f-ink2", mono=True)
    f.line(X(0), 172, X(35), 172, role="io", width=1.4)
    f.text(420, 220, "内容到轮到它的那一刻才填：越晚决定，越能照顾当时的情形", 12.5, "f-ink2")
    for m in f.lint():
        raise GenError(f"uvm_handshake：{m}")
    return markup.figure(pg, f.svg(), cap, cls="", ident="uvm_handshake", src="取自 make step-seq 的输出")


WHAT = {"tmr_reset": "LOAD 的复位值写错", "tmr_load8": "LOAD 的高 8 位写不进去", "tmr_alias": "地址少看一位，写 ID 会改到 CTRL", "tmr_w1c": "往 STATUS 写 0 也会清零", "tmr_lost": "置 1 和清零撞在一起时，事件丢了"}
TESTS = ["reset_test", "bash_test", "isolate_test", "event_test", "race_test", "random_test"]


def _hunt(cmd, scope=TMR, where=LAB):
    res = runner.run(cmd, where, scope=scope)
    got = {m[1]: m[2].split() for m in re.finditer(r"^  错误 \d +(tmr_\w+) +(.+?) *$", res.out, re.M)}
    if set(got) != set(WHAT) or any(len(v) != 6 for v in got.values()) or "误报" in res.out.split("PASS")[0].split("FAIL")[0]:
        raise GenError(f"{cmd} 的输出认不出来：\n{res.out[-1500:]}")
    return {d: [c == "抓住" for c in v] for d, v in got.items()}


@gen("uvm_hunt")
def hunt(pg, pos, kw, cap):
    a, b = _hunt("make -s hunt-tmr"), _hunt("make -s hunt-tmr NOSB=1")
    # 正文说：每个错误都有一个专门的测试抓得住；拿掉参考模型，错误 5 谁也抓不住，别的还抓得住
    if any(not any(v) for v in a.values()) or any(b["tmr_lost"]) or any(not any(b[d]) for d in WHAT if d != "tmr_lost"):
        raise GenError(f"谁抓住了谁，和正文说的不符：{a} {b}")
    rows = []
    for i, d in enumerate(WHAT):
        cells = [('<span class="yes">✓</span>' + ("" if b[d][k] else " *")) if hit else "" for k, hit in enumerate(a[d])]
        rows.append([f"<b>错误 {i + 1}</b>　{escape(WHAT[d])}", *cells])
    return table(["倒计时器的五个错误", *[code(t.removesuffix("_test")) for t in TESTS]], rows, ".cccccc") + '<p class="tblnote">✓ 抓住了。带 * 的，拿掉参考模型就抓不住。空白是没有发现。表头省去了名字后面的 <code>_test</code>。</p>'


@gen("uvm_seeds")
def seeds(pg, pos, kw, cap):
    out = lab("make -s seeds", TMR + ["labs/uvm/seeds.py"])
    got = {d: (int(x), int(y)) for d, x, y in re.findall(r"^  错误 \d +(tmr_\w+) +抓住 (\d+) +抓住 (\d+) *$", out, re.M)}
    if set(got) != {"tmr_reset", "tmr_load8", "tmr_lost"}:
        raise GenError(f"make seeds 的输出认不出来：\n{out}")
    r, l, e = got["tmr_reset"], got["tmr_load8"], got["tmr_lost"]
    # 正文说：错误 1 加笔数没有用；错误 2 一次都抓不住；错误 5 一千笔有时漏，一万笔全部抓住
    if not (r[0] == r[1] and 5 <= r[0] <= 15 and l == (0, 0) and 10 <= e[0] < 20 and e[1] == 20):
        raise GenError(f"换种子的结果和正文说的不符：{got}")
    names = ["错误 1（复位值）", "错误 2（高 8 位）", "错误 5（撞在一起）"]
    svg = chart.group_col(names, [("每次 1000 笔", [r[0], l[0], e[0]]), ("每次 10000 笔", [r[1], l[1], e[1]])], title="random_test 换 20 个种子，抓住了几次", unit=" 次", pw=560, h=260)
    return chart_figure(pg, [svg], cap, ["错误", "每次 1000 笔", "每次 10000 笔"], [[names[i], f"{v[0]} / 20", f"{v[1]} / 20"] for i, v in enumerate((r, l, e))], ident="uvm_seeds")


@gen("uvm_worth")
def worth(pg, pos, kw, cap):
    d = json.loads((ROOT / "labs/cocotb/compare/compare.json").read_text(encoding="utf-8"))
    t = d["time"]
    busy = any(t[m]["run10000"]["wall"] > 1.25 * t[m]["run10000"]["cpu"] for m in ("plain", "cocotb"))      # 这两样从头到尾只有一个进程：实际时间比 CPU 时间长得多，就是有别的程序在抢
    key, what = ("cpu", "CPU 时间") if busy else ("wall", "实际时间")
    ms = ("plain", "class", "uvm")
    sec = lambda v: f"{v:.2f} 秒" if v < 1 else f"{v:.1f} 秒"  # noqa: E731
    # 正文说：UVM 的行数最多，编译要等的时间比 class 的长几倍
    if not (d["loc"]["uvm"] > d["loc"]["class"] > d["loc"]["plain"] and t["uvm"]["build"][key] > 2 * t["class"]["build"][key]):
        raise GenError(f"规模的对照和正文说的不符：{d['loc']}")
    rows = [["代码行数（不算注释）", *[str(d["loc"][m]) for m in ms]], [f"编译（{what}）", *[sec(t[m]["build"][key]) for m in ms]],
            [f"跑一万笔（{what}）", *[sec(t[m]["run10000"][key]) for m in ms]]]
    note = '<p class="tblnote">量的时候别的程序在抢 CPU，所以列的是 CPU 时间，求解器用掉的不在里面。</p>' if busy else ""
    return table(["同一个 FIFO", "一个 module", "分层的 class", "UVM"], rows, ".rrr") + note

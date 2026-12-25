"""cocotb 一章的数据图和表。数字来自 labs/cocotb 里的运行，和 compare/ 里存下来的 compare.json、converge.json。

正文里凡是用文字说出来的结论，这里都核对一遍：重新量过之后不再成立，构建就会失败。
"""
import json
import math
import re
import statistics

import chart
import markup
import runner
from env import ROOT
from figlib import Fig
from genlib import GenError, chart_figure, code, escape, gen, table

LAB = "labs/cocotb"
BASE = ["labs/cocotb/run.py", "labs/cocotb/steps", "labs/cocotb/bench", "labs/oop/fifo.sv", "labs/uvm/tmr.sv", "labs/uvm/bugs"]
KINDS = [("plain", "普通的 module", "io"), ("class", "分层的 class", "ctl"), ("uvm", "UVM", "gold"), ("cocotb", "cocotb", "comb")]


def data(name):
    return json.loads((ROOT / LAB / "compare" / name).read_text(encoding="utf-8"))


@gen("cocotb_queue")
def queue(pg, pos, kw, cap):
    res = runner.run("make -s step-tasks", LAB, scope=BASE)
    put = {int(i): int(t) for t, i in re.findall(r"^ +(\d+) ns  放进 (\d)$", res.out, re.M)}
    got = {int(i): int(t) for t, i in re.findall(r"^ +(\d+) ns       取出 (\d)$", res.out, re.M)}
    if put != {0: 0, 1: 0, 2: 10, 3: 20, 4: 30} or got != {k: 10 * (k + 1) for k in range(5)}:
        raise GenError(f"make step-tasks 的时刻变了：放进 {put}，取出 {got}")
    f = Fig(840, 268)
    x0, k = 130, 12.4

    def X(t):
        return x0 + t * k
    for t in range(0, 51, 10):
        f.line(X(t), 26, X(t), 224, role="io", width=1, dash=True)
        f.text(X(t), 240, f"{t} ns", 11.5, "f-ink2", mono=True)
    for i in range(5):
        y = 32 + i * 38
        f.text(x0 - 16, y + 14, f"第 {i} 件", 12.8, "f-ink", anchor="end", weight=600)
        ask = put[i - 1] if i else 0
        if put[i] > ask:
            f.raw(f'<rect x="{X(ask) + 1.5:g}" y="{y}" width="{(put[i] - ask) * k - 3:g}" height="28" rx="6" class="f-hot" stroke-width="1.3" stroke-dasharray="5 4" fill-opacity=".35"/>')
            f.text((X(ask) + X(put[i])) / 2, y + 14, "满了，等", 12, "f-ink")
        f.raw(f'<rect x="{X(put[i]) + 1.5:g}" y="{y}" width="{(got[i] - put[i]) * k - 3:g}" height="28" rx="6" class="f-ctl" stroke-width="1.3"/>')
        f.text((X(put[i]) + X(got[i])) / 2, y + 14, "在 Queue 里", 12, "f-ink", weight=600)
    f.text(420, 12, "取的一方每 10 ns 拿走一件", 12.5, "f-ink2")
    for m in f.lint():
        raise GenError(f"cocotb_queue：{m}")
    return markup.figure(pg, f.svg(), cap, cls="", ident="cocotb_queue", src="取自 make step-tasks 的输出")


WHAT = {"tmr_reset": "LOAD 的复位值写错", "tmr_load8": "LOAD 的高 8 位写不进去", "tmr_alias": "地址少看一位，写 ID 会改到 CTRL", "tmr_w1c": "往 STATUS 写 0 也会清零", "tmr_lost": "置 1 和清零撞在一起时，事件丢了"}
TESTS = ["reset_test", "bash_test", "isolate_test", "event_test", "race_test", "random_test"]


def _hunt(cmd):
    res = runner.run(cmd, LAB, scope=BASE + ["labs/cocotb/hunt.py"])
    got = {m[1]: m[2].split() for m in re.finditer(r"^  错误 \d +(tmr_\w+) +(.+?) *$", res.out, re.M)}
    if set(got) != set(WHAT) or any(len(v) != 6 for v in got.values()) or "误报" in res.out.split("PASS")[0].split("FAIL")[0]:
        raise GenError(f"{cmd} 的输出认不出来：\n{res.out[-1500:]}")
    return {d: [c == "抓住" for c in v] for d, v in got.items()}


@gen("cocotb_hunt")
def hunt(pg, pos, kw, cap):
    a, b = _hunt("make -s hunt-tmr"), _hunt("make -s hunt-tmr NOSB=1")
    # 正文说：每个错误都有测试抓得住；随机测试抓到四种，唯独漏了高 8 位；没有参考模型，随机测试什么也抓不住，错误 5 谁也抓不住
    if (any(not any(v) for v in a.values()) or [a[d][5] for d in WHAT] != [True, False, True, True, True] or any(b[d][5] for d in WHAT) or any(b["tmr_lost"])
            or not a["tmr_reset"][1] or b["tmr_reset"][1]):
        raise GenError(f"谁抓住了谁，和正文说的不符：{a} {b}")
    rows = []
    for i, d in enumerate(WHAT):
        rows.append([f"<b>错误 {i + 1}</b>　{escape(WHAT[d])}", *[('<span class="yes">✓</span>' + ("" if b[d][k] else " *")) if hit else "" for k, hit in enumerate(a[d])]])
    return table(["倒计时器的五个错误", *[code(t.removesuffix("_test")) for t in TESTS]], rows, ".cccccc") + '<p class="tblnote">✓ 抓住了。带 * 的，拿掉参考模型就抓不住。空白是没有发现。表头省去了名字后面的 <code>_test</code>。</p>'


@gen("cocotb_converge")
def converge(pg, pos, kw, cap):
    d = data("converge.json")
    names = {"base": "均匀随机", "corner": "数据专挑 00 和 FF", "pressure": "两侧配合", "closing": "看着覆盖率走"}
    mid = {k: statistics.median(d["kinds"][k]["full"]) for k in names}
    # 正文说：均匀随机最慢，差别按倍算；两侧配合和看着覆盖率走，一样快
    if not (mid["base"] > 2 * mid["corner"] > 4 * mid["pressure"] and abs(mid["pressure"] - mid["closing"]) < 15 and max(d["kinds"]["base"]["full"]) > 1000):
        raise GenError(f"收敛的快慢和正文说的不符：{mid}")
    keep = [i for i, g in enumerate(d["grid"]) if g <= 500]
    svg = chart.line_chart([(names[k], [d["kinds"][k]["median"][i] for i in keep]) for k in names], [str(d["grid"][i]) for i in keep], title="碰到了几个仓（十个种子的中位数）", xlabel="已经送了几笔", pw=470, h=290)
    rows = [[names[k], f"{mid[k]:.0f}", f"{min(d['kinds'][k]['full'])} – {max(d['kinds'][k]['full'])}"] for k in names]
    return chart_figure(pg, [svg], cap, ["激励", "碰齐 40 个仓要几笔（中位数）", "十个种子里最少 – 最多"], rows, ident="cocotb_converge")


@gen("cocotb_compare")
def compare(pg, pos, kw, cap):
    d = data("compare.json")
    t, loc = d["time"], d["loc"]
    busy = any(t[m]["run10000"]["wall"] > 1.25 * t[m]["run10000"]["cpu"] for m in ("plain", "cocotb"))      # 这两样从头到尾只有一个进程：实际时间比 CPU 时间长得多，就是有别的程序在抢
    key, what = ("cpu", "CPU 时间") if busy else ("wall", "实际时间")
    slow = t["cocotb"]["run10000"]["cpu"] / t["plain"]["run10000"]["cpu"]
    # 正文说：普通的代码最少，cocotb 多两三成；class 和 UVM 都多一倍以上；cocotb 跑起来慢一个数量级上下；编译只有 class 和 UVM 要等
    if not (1.15 * loc["plain"] < loc["cocotb"] < 1.35 * loc["plain"] and loc["class"] > 2 * loc["cocotb"] and loc["uvm"] > loc["class"] and 4 < slow < 40
            and max(t["plain"]["build"]["cpu"], t["cocotb"]["build"]["cpu"]) < 1 < t["class"]["build"]["cpu"] < t["uvm"]["build"]["cpu"]):
        raise GenError(f"对照和正文说的不符：行数 {loc}，cocotb 慢 {slow:.1f} 倍")
    sim = {"plain": "Icarus", "class": "Verilator", "uvm": "Verilator", "cocotb": "Icarus"}
    sec = lambda v: f"{v:.2f} 秒" if v < 1 else f"{v:.1f} 秒"  # noqa: E731
    rows = [["仿真器", *[sim[m] for m, _, _ in KINDS]], ["代码行数（不算注释）", *[str(loc[m]) for m, _, _ in KINDS]],
            [f"编译（{what}）", *[sec(t[m]["build"][key]) for m, _, _ in KINDS]], [f"跑一万笔（{what}）", *[sec(t[m]["run10000"][key]) for m, _, _ in KINDS]],
            ["1000 笔碰到几个仓（共 41）", *["、".join(str(x) for x in sorted(set(d["cov"][m]))) for m, _, _ in KINDS]]]
    v = t["cocotb_vl"]
    note = f"cocotb 也可以配 Verilator：编译 {sec(v['build'][key])}，跑一万笔 {sec(v['run10000'][key])}。"
    if busy:
        note += "量的时候别的程序在抢 CPU，所以列的是 CPU 时间，约束求解器用掉的不在里面。"
    return table(["同一个 FIFO", *[n for _, n, _ in KINDS]], rows, ".rrrr") + f'<p class="tblnote">{note}</p>'


BUGS = {"A": "判断装满时，把两圈看成一圈", "B": "判断装满时，位宽算错", "C": "满了还照样写", "D": "又写又读时，读指针没前进", "E": "写 0 时省掉了写操作", "F": "12 个周期没人取，就扔掉"}


@gen("cocotb_bugs")
def bugs(pg, pos, kw, cap):
    d = data("compare.json")["bugs"]
    flat = [v for m, _, _ in KINDS for b in BUGS for v in d[m][b]]
    ratio = max(max(d[m][b]) / min(d[m][b]) for m, _, _ in KINDS for b in BUGS)
    over = all(max(min(d[m][b]) for m, _, _ in KINDS) < min(max(d[m][b]) for m, _, _ in KINDS) for b in BUGS)
    # 正文说：一个都没有漏；换个种子能差上百倍；每个错误，四种测试台的范围都互相重叠
    if any(v is None for v in flat) or ratio < 100 or not over:
        raise GenError(f"抓错误的快慢和正文说的不符：最大相差 {ratio:.0f} 倍，范围都重叠：{over}")
    f = Fig(840, 420)
    x0, k = 250, 172

    def X(v):
        return x0 + math.log10(v) * k
    for v in (1, 3, 10, 30, 100, 300, 1000):
        f.line(X(v), 44, X(v), 386, role="io", width=1, dash=True)
        f.text(X(v), 400, str(v), 11.5, "f-ink2", mono=True)
    for j, (_, name, role) in enumerate(KINDS):
        x = 250 + j * 142
        f.raw(f'<rect x="{x}" y="14" width="26" height="9" rx="4.5" class="f-{role}" stroke-width="1.2"/>')
        f.text(x + 33, 18.5, name, 12.3, "f-ink", anchor="start")
    for i, (b, what) in enumerate(BUGS.items()):
        y = 52 + i * 56
        f.text(16, y + 12, f"错误 {b}", 13, "f-ink", anchor="start", weight=700)
        f.text(16, y + 31, what, 11.8, "f-ink2", anchor="start")
        for j, (m, _, role) in enumerate(KINDS):
            v, yy = d[m][b], y + j * 11
            f.raw(f'<rect x="{X(min(v)):.1f}" y="{yy}" width="{max(6, X(max(v)) - X(min(v))):.1f}" height="8" rx="4" class="f-{role}" stroke-width="1.2"/>')
            f.dot(X(statistics.median(v)), yy + 4, role, 3.8)
    f.text(X(30), 414, "第几次读出时发现（对数刻度）", 11.8, "f-ink2")
    for m in f.lint():
        raise GenError(f"cocotb_bugs：{m}")
    return markup.figure(pg, f.svg(), cap, cls="", ident="cocotb_bugs", src="labs/cocotb/compare/compare.json")


@gen("cocotb_formal")
def formal(pg, pos, kw, cap):
    d = data("compare.json")["formal"]
    good = d["fifo"]
    bad = {v["no"]: v for k, v in d.items() if k != "fifo"}
    # 正文说：静态检查只看得见一个；形式验证六个都找到，正确的那份 20 步之内没有反例
    if good["caught"] or good["lint"] or set(bad) != set(BUGS) or not all(v["caught"] for v in bad.values()) or sum(bool(v["lint"]) for v in bad.values()) != 1:
        raise GenError(f"静态检查或形式验证的结果和正文说的不符：{d}")
    rows = [["正确的 FIFO", "没有警告", "20 步之内没有反例"]]
    for b, what in BUGS.items():
        v = bad[b]
        rows.append([f"<b>错误 {b}</b>　{escape(what)}", "、".join(code(x) for x in v["lint"]) if v["lint"] else "没有警告", f"第 {v['step']} 步就有反例"])
    return table(["", "静态检查", "形式验证"], rows, "...")

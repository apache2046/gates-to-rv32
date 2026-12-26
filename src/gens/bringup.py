"""bringup 一章的生成器：数据图、步骤表、正文里的数、两个部件的数据。算数的全是 pcb/bringup 里的程序，这里只负责摆上页面。"""
from __future__ import annotations

import ast
import base64
import json
import re
import zlib
from html import escape
from pathlib import Path

import chart
import markup
import runner
from figlib import Fig
from genlib import GenError, chart_figure, data_block, gen, lab_module, table

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "pcb" / "bringup"
plots = lab_module("pcb/bringup/plots.py")
SMALL, BIG = ("pcb/flow/out/count4/count4.net", "pcb/flow/out/count4/board.json"), ("pcb/g1/out/g1.net", "pcb/g1/out/board.json")
CORE = [f"pcb/bringup/{f}.py" for f in ("show", "board", "circuit", "chips", "bench", "faults", "pick", "atlas")] + ["pcb/flow/lib/netlist.py", *SMALL, *BIG]
USES = {"oven.py": CORE, "probe.py": [], "wobble.py": [], "touch.py": ["pcb/si/*.py", "pcb/si/data/*", "pcb/g1/out/stats.json"], "order.py": ["pcb/bringup/data/*.csv", "pcb/g1/out/fab/g1-bom.csv"],
        "smoke.py": CORE, "first.py": CORE, "halve.py": [*CORE, "pcb/bringup/first.py"], "five.py": [*CORE, "pcb/bringup/first.py"],
        "who.py": [*CORE, "pcb/bringup/first.py", "pcb/bringup/selftest.py", "computer/pins.csv"], "webdata.py": [*CORE, "pcb/bringup/oven.py", "pcb/flow/out/count4/front.svg", "pcb/g1/out/front.svg"]}


def lab(command: str):
    """在 pcb/bringup 里运行一个程序，取回它的 JSON。只有它用到的文件变了才重跑。"""
    program = command.split()[0]
    scope = [f"pcb/bringup/{program}", "pcb/bringup/show.py", *USES[program]]
    if lost := [f for f in scope if "*" not in f and not (ROOT / f).exists()]:         # 名字写错了，runner 不会说，只是以后再也不重跑
        raise GenError(f"没有这个文件：{lost}")
    r = runner.run(f"python3 -B {command}" + ("" if program == "webdata.py" else " --json"), "pcb/bringup", save=[], scope=scope)
    if r.rc and program != "oven.py":
        raise GenError(f"{command} 返回 {r.rc}\n{r.out[-1500:]}")
    return json.loads(r.out.strip().splitlines()[-1])


# ───────────────────────── 数据图 ─────────────────────────
@gen("bringup_plot")
def plot(pg, pos, kw, cap):
    """@gen bringup_plot 名字 :: 图注　　名字见 pcb/bringup/plots.py 的 PLOTS"""
    command, draw = plots.PLOTS[pos[0]]
    svgs, head, rows = draw(lab(command))
    return chart_figure(pg, svgs, say_in(cap), head, rows, ident=f"bringup_{pos[0]}", src="自己的程序算的")


# IPC 的统计：37 亿个焊点里挑出来的 120 万处缺陷，2007 年（E9-S03，表 3）。第三个数：原文说电气测试多半放它过去
DEFECTS = [("锡太少", 31.1, 1), ("放歪了", 23.4, 1), ("零件没有装", 14.2, 0), ("断开", 13.0, 0), ("短路", 9.6, 0), ("零件翘起", 6.3, 1), ("零件坏了", 1.3, 0), ("其他", 1.1, 0)]


@gen("bringup_defects")
def defects(pg, pos, kw, cap):
    svg = chart.stack_hbar([(n, [0.0 if x else v, v if x else 0.0]) for n, v, x in DEFECTS], ["电气测试多半查得出", "多半查不出，会卖到用户手里"], title="120 万处焊接缺陷，各占百分之几", unit="%", w=620, digits=1)
    return chart_figure(pg, [svg], cap, ["缺陷", "占 %", "电气测试"], [[n, f"{v}", "多半查不出" if x else "多半查得出"] for n, v, x in DEFECTS], ident="bringup_defects", src="IPC E9-S03，表 3")


# ───────────────────────── 第一次通电的步骤表 ─────────────────────────
@gen("bringup_first")
def first(pg, pos, kw, cap):
    rows, act = [], ""
    for k, (doing, where, got, right, who, _) in enumerate(lab("first.py")["steps"], 1):
        act = doing or act
        rows.append([str(k), f"<b>{escape(doing)}</b>" if doing else "", re.sub(r"(\d) (?=V)", "\\1\u00a0", escape(where)), *(f'<span style="white-space:nowrap">{escape(x)}</span>' for x in (got, right, " ".join(who) or "–"))])
    return f'<p>{markup.inline(say_in(cap), pg)}</p>' + table(["", "做什么", "看哪里", "算出来", "这样算对", "不对，先查"], rows, "r", cls="wide")


# ───────────────────────── 采得太慢 ─────────────────────────
@gen("bringup_alias")
def alias(pg, pos, kw, cap):
    d = lab("probe.py --alias 24")
    fs, seen = next((r[0], r[1]) for r in d["rows"])
    bits, n = d["bits"], 27
    f = Fig(860, 250)
    x0, w, hi, lo = 128, 724, 46, 92
    T = n / fs                                                       # 画多长时间，微秒
    X = lambda t: x0 + w * t / T                                     # noqa: E731
    per = 1 / d["f"]
    path, t = f"M{X(0):.1f} {hi}", -0.1 * per                        # 和 probe.py 里一样，第 0 次采样在周期的十分之一处
    edges = [t + k * per / 2 for k in range(1, int(T / per * 2) + 3)]
    level = hi
    for e in edges:
        if 0 < e < T:
            level = lo if level == hi else hi
            path += f"H{X(e):.1f}V{level}"
    f.raw(f'<path d="{path}H{X(T):.1f}" class="b-none s-io" stroke-width="1.5"/>')
    f.text(8, 60, "真的时钟", 13.5, anchor="start", weight=650)
    f.text(8, 80, f"{d['f']:g} MHz", 12, "f-ink2", anchor="start")
    y1, y0 = 158, 204
    pts = ""
    for k in range(n):
        x, y = X(k / fs), hi if bits[k] else lo
        f.dot(x, y, "hot", 4)
        z = y1 if bits[k] else y0
        f.line(x, y + 6, x, z - 5, role="hot", width=0.7, dash=True)
        pts += f"{'M' if not k else 'H'}{x:.1f}{f' {z}' if not k else ''}" + (f"V{z}" if k else "")
        f.dot(x, z, "hot", 3)
    f.raw(f'<path d="{pts}H{X(T):.1f}" class="b-none s-hot" stroke-width="2.2"/>')
    f.text(8, 172, "屏幕上看到的", 13.5, anchor="start", weight=650)
    f.text(8, 192, f"{seen:g} MHz", 12, "t-hot", anchor="start", weight=650)
    f.text(X(T / 2), 236, f"每秒采 {100 * fs:g} 万次：两次采样之间，时钟走了一圈多一点点", 12.5, "f-ink2")
    for m in f.lint():
        pg.warns.append(f"图 bringup_alias：{m}")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident="bringup_alias", src="probe.py 采的")


# ───────────────────────── 部件的数据 ─────────────────────────
@gen("bringup_data")
def data(pg, pos, kw, cap):
    """测试台的两块板和模型，压缩以后嵌进页面；炉子的数。两个部件共用的 bringup_lib.js 也在这里带上。"""
    pg.widgets.add("bringup_lib")
    out = []
    for ident, command in (("models", "webdata.py models"), ("count4", "webdata.py board count4"), ("g1", "webdata.py board g1")):
        z = zlib.compressobj(9, zlib.DEFLATED, -15)
        raw = json.dumps(lab(command), ensure_ascii=False, separators=(",", ":")).encode()
        out.append(f'<script type="text/plain" id="bringup-{ident}">{base64.b64encode(z.compress(raw) + z.flush()).decode()}</script>')
    return "".join(out) + data_block("bringup-oven", lab("webdata.py oven"))


# ───────────────────────── 正文里的数 ─────────────────────────
FACTS: dict[str, str] = {}


def facts() -> dict[str, str]:
    """正文里会随板子变化的数，都从程序来。"""
    if FACTS:
        return FACTS
    c, f, half, big = lab("order.py")["cost"], lab("first.py"), lab("halve.py"), lab("halve.py --board g1")
    small, five, who, puff = lab("first.py --board count4"), lab("five.py --count 1"), lab("who.py"), lab("smoke.py --all 1")
    turn = lab("smoke.py --n 7")["rows"]
    if puff["rows"][1][1]:
        raise GenError("正文说：限 50 mA，一种毛病也烧不掉零件。现在不是这样了")
    curve, box, plate = lab("oven.py"), lab("oven.py --way toaster"), lab("oven.py --way plate")
    toaster = lambda r: lab("oven.py --way toaster " + " ".join(f"--{k} {v:g}" for k, v in r.items()))                   # noqa: E731
    touch, same = lab("touch.py"), toaster(curve["recipe"])
    mine = toaster(ast.literal_eval((LAB / "sol/recipe.py").read_text(encoding="utf-8").split("RECIPE = ")[1]))
    if curve["lamp"] > 50 or max(g[1] for g in same["judge"][:4]) > 217:
        raise GenError(f"正文说：热风炉里灯在 220 °C 以上不超过 50 秒；工厂的曲线搬进小烤箱，锡化不了。现在是 {curve['lamp']} 秒、{same['judge'][:4]}")
    ways = {n: (m, top) for n, m, top, _ in half["ways"]}
    gways = {n: (m, top) for n, m, top, _ in big["ways"]}
    info, sym, one = "每一表都挑信息量最大的", "从症状查起，沿着线往回量", "从第一个零件查起"
    tops = [g[1] for g in curve["judge"]]
    if not 5 <= touch["most"][0] < 10 or not 1 <= touch["most"][1] < 5:
        raise GenError(f"正文说：FPGA 夹得住 5 pF 的夹子，夹不住 10 pF 的探头；自己的芯片只受得了 1 pF 的有源探头。现在是 {touch['most']}")
    FACTS.update({
        "one_cost": f"{c['1'][3]:.2f}", "one_used": str(c["1"][0]), "one_buy": f"{c['1'][2]:,}", "five_cost": f"{c['5'][3]:.2f}", "five_each": f"{c['5'][3] / 5:.2f}", "five_buy": f"{c['5'][2]:,}", "five_used": str(c["5"][0]),
        "faults": f"{f['total']:,}", "caught": str(f["total"] - f["missed"]), "missed": str(f["missed"]), "missed_eye": str(f["missed_eye"]), "steps": str(len(f["steps"])), "eye": str(f["eye"]),
        "lamp": str(curve["lamp"]), "lamp_box": str(mine["lamp"]),
        "i_row": str(f["awake"][0]), "awake": f"{1000 * f['awake'][1]:.0f}", "alone": f"有 {f['awake'][2]} 种" if f["awake"][2] else "一种也没有",
        "s_faults": str(small["total"]), "s_caught": str(small["total"] - small["missed"]), "s_missed": str(small["missed"]),
        "seen": str(half["seen"]), "info": f"{ways[info][0]:.1f}", "info_top": str(ways[info][1]), "sym": f"{ways[sym][0]:.0f}", "one": f"{ways[one][0]:.0f}",
        "g_seen": str(big["seen"]), "g_info": f"{gways[info][0]:.0f}", "g_sym": f"{gways[sym][0]:.0f}",
        "kin": str(five["kin"]), "by_table": str(five["table"]), "nobody": str(who["none"]), "nobody_eye": str(who["eye"]), "later": str(who["all"] - who["table"] - who["none"]),
        "burn": str(puff["rows"][-1][1]), "hot": turn[-1][5].split()[0], "cool": turn[1][5].split()[0], "late": f"{curve['late']:.0f}", "late_box": f"{box['late']:.0f}", "late_plate": f"{plate['late']:.0f}",
        "same_late": f"{same['late']:.0f}", "same_top": f"{max(g[1] for g in same['judge'][:4]):.0f}", "dear2": f"{100 * sum(m for m, _ in lab('order.py')['dear'][:2]) / c['5'][3]:.0f}",
        "spread": f"{curve['spread']:.0f}", "spread0": f"{lab('oven.py --copper 0')['spread']:.0f}", "top": f"{max(tops):.0f}", "touch0": f"{touch['rows'][0][2][1]:.2f}", "touch5": f"{next(r for r in touch['rows'] if r[1] == 5)[2][1]:.2f}", "most_fpga": f"{touch['most'][0]:.1f}", "most_own": f"{touch['most'][1]:.1f}"})
    return FACTS


def say_in(text: str) -> str:
    def put(m):
        if m[1] not in facts():
            raise GenError(f"没有 {m[1]} 这个数；有的是 {' '.join(facts())}")
        return facts()[m[1]]
    return re.sub(r"<<(\w+)>>", put, text)


@gen("bringup_say")
def say(pg, pos, kw, cap):
    """@gen bringup_say :: <<faults>> 种毛病里……"""
    return f"<p>{markup.inline(say_in(cap), pg)}</p>"

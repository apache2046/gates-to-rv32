"""schematic 一章的生成器：KiCad 画的原理图、数据图、正文里的数、部件用的数据。画图的代码是 pcb/sch/sch_plots.py，读者用 make plot-… 画的是同一份。"""
from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path

import markup
import runner
from genlib import GenError, chart_figure, data_block, gen, lab_module, table

ROOT = Path(__file__).resolve().parents[2]
SCH = ROOT / "pcb" / "sch"
sch_plots = lab_module("pcb/sch/sch_plots.py")
NET = ["net.py", "rules.py", "/pcb/g1/out/g1.net", "/pcb/flow/lib/netlist.py"]            # / 开头的从课程的根目录算起，别的在 pcb/sch 里
USES = {"rules.py": [*NET, "data/steps.txt"], "budget.py": ["data/loads.csv", "data/regulators.csv"], "startup.py": NET, "cap.py": ["data/caps.csv"], "first.py": ["first.sv"],
        "dac.py": ["data/pads.csv"], "shifter.py": []}


def lab(command: str):
    """在 pcb/sch 里运行一个程序，取回它的 JSON。只有它用到的文件变了才重跑。"""
    program = command.split()[0]
    scope = [f[1:] if f.startswith("/") else f"pcb/sch/{f}" for f in ("show.py", program, *USES[program])]
    if lost := [f for f in scope if not (ROOT / f).exists()]:                          # 名字写错了，说清楚是哪一个
        raise GenError(f"没有这个文件：{lost}")
    r = runner.run(f"python3 -B {command} --json", "pcb/sch", scope=scope)
    if r.rc:
        raise GenError(f"{command} 返回 {r.rc}\n{r.out[-1500:]}")
    return json.loads(r.out.strip().splitlines()[-1])


# ───────────────────────── 原理图 ─────────────────────────
# 从整张图上剪下来的，有的剪窄了，有的带进来一块别人的东西。单位毫米，图上一格是 2.54
WIDER = {}                                              # 图的名字: 左、上、右、下各多露出多少
HIDE = {}                                               # 图的名字: 这一块不画
LOWER = {"memory_chips": 0.45}                          # 芯片里竖着写的 GND 往下挪一点，KiCad 的符号里它碰到了 IO3 的名字


def drawing(board: str, name: str) -> str:
    home = {"g1": ROOT / "pcb/g1/out/page", "reset": SCH / "reset/out/page", "symbols": SCH / "symbols/out/page"}[board]
    f = home / f"{name}.svg"
    if not f.exists():
        raise GenError(f"没有 {f.relative_to(ROOT)}")
    svg = re.sub(r"<title>.*?</title>", "", f.read_text(encoding="utf-8"))
    m = re.match(r'(<svg [^>]*?viewBox=")([\d. -]+)" width="([\d.]+)" height="[\d.]+"([^>]*>)', svg)
    x, y, w, h = map(float, m[2].split())
    px = float(m[3]) / w                                                            # 一毫米画成几个像素
    body = svg[m.end():].rstrip().removesuffix("</svg>")
    if name in LOWER:
        body = re.sub(r'y="([\d.]+)"([^>]*rotate\(-90 [\d.]+) ([\d.]+)\)">GND<', lambda g: f'y="{float(g[1]) + LOWER[name]:.2f}"{g[2]} {float(g[3]) + LOWER[name]:.2f})">GND<', body)
    a, t, r, b = WIDER.get(name, (0, 0, 0, 0))
    x, y, w, h = x - a, y - t, w + a + r, h + t + b
    hole = HIDE.get(name)
    path = f"M{x:g} {y:g}h{w:g}v{h:g}h{-w:g}z" + (f"M{hole[0]} {hole[1]}H{min(hole[2], x + w):g}V{min(hole[3], y + h):g}H{hole[0]}z" if hole else "")
    return (f'{m[1]}{x:g} {y:g} {w:g} {h:g}" width="{w * px:.0f}" height="{h * px:.0f}" style="max-width:100%;height:auto"{m[4]}'
            f'<clipPath id="cut-{board}-{name}"><path clip-rule="evenodd" d="{path}"/></clipPath><g clip-path="url(#cut-{board}-{name})">{body}</g></svg>')


@gen("schematic_page")
def page(pg, pos, kw, cap):
    """@gen schematic_page 名字 [名字 …] [board=g1] :: 图注　　几张并排放，放不下就换行"""
    board = kw.get("board", "g1")
    arts = [drawing(board, n) for n in pos]
    art = arts[0] if len(arts) == 1 else '<div style="display:flex;flex-wrap:wrap;gap:18px;justify-content:center;align-items:center">' + "".join(f'<div style="flex:0 1 auto;min-width:0;max-width:100%">{a}</div>' for a in arts) + "</div>"
    pg.stats["fig"] += 1
    return markup.figure(pg, art, cap, cls="draw", ident=f"sch_{pos[0]}", src="KiCad 画的")


SYMBOLS = [("resistor", "电阻", "R", "值写在旁边：`10k` 是一万欧，`4k7` 是 4.7 kΩ"), ("capacitor", "电容", "C", "`100n` 是 100 nF。两头都接在电源和地上的，是去耦电容"),
           ("led", "发光二极管", "D", "三角形是电流能走的方向，小箭头是光"), ("transistor", "场效应管", "Q", "1 门极，2 源极，3 漏极。数字电路里当开关用"),
           ("button", "按键", "SW", "平时两头不通，按下才通"), ("crystal", "晶体", "Y", "自己不会振，要靠芯片里的放大器推它"), ("fuse", "自恢复保险丝", "F", "电流大了就变成大电阻，凉下来再恢复"),
           ("ferrite", "磁珠", "FB", "直流通行无阻，高频过不去"), ("chip", "芯片", "U", "里面的字是引脚的名字，外面的数是引脚号。脚按功能排，和实物上的次序无关"),
           ("gate", "缓冲器，四路里的 A 路", "U", "一颗芯片可以拆成几块画，U9A 到 U9D 是同一颗。小圆圈：低电平有效"), ("rails", "电源符号", "", "向上是正电源，向下是地。同名的全部相连，图上不画线"),
           ("label", "网络名", "", "写着同一个名字的线，就是同一根线，隔着一张图也算"), ("joined", "有圆点", "", "三头连在一起"), ("crossed", "没有圆点", "", "只是交叉，互不相干"),
           ("unused", "叉", "", "故意不接的脚。不打叉，检查的程序会来问你是不是忘了"), ("flag", "电源旗子", "", "告诉检查程序：这一路有人供电，只是人不在图上")]


@gen("schematic_symbols")
def symbols(pg, pos, kw, cap):
    """常见符号的表。图是 KiCad 自己画的，剪成小块。"""
    rows = []
    for name, zh, ref, what in SYMBOLS:
        svg = re.sub(r'width="[\d.]+" height="[\d.]+"', 'width="148" height="116"', drawing("symbols", name), count=1)
        rows.append([f'<div style="width:148px">{svg}</div>', f"<b>{escape(zh)}</b>" + (f"<br><code>{ref}</code>" if ref else ""), markup.inline(what, pg)])
    half = (len(rows) + 1) // 2
    pairs = [a + b for a, b in zip(rows[:half], rows[half:] + [["", "", ""]])]
    return table(["符号", "名字，位号", "看见它的时候", "符号", "名字，位号", "看见它的时候"], pairs, cls="wide")


@gen("schematic_sheet")
def sheet(pg, pos, kw, cap):
    """整张图纸上十二个框各在哪里。位置和大小从 pcb/g1/sheet.py 里读。"""
    text = (ROOT / "pcb/g1/sheet.py").read_text(encoding="utf-8")
    size = {m[1]: (float(m[2]), float(m[3]), re.split("[：:，]", m[4])[0]) for m in re.finditer(r's\.frame\("(\w+)", 0, 0, ([\d.]+), ([\d.]+), "([^"]+)"', text)}
    place = {m[1]: (float(m[2]), float(m[3])) for m in re.finditer(r"(\w+): \(([\d.]+), ([\d.]+)\)", text[text.index("places = {"):])}
    if len(size) != 12 or set(size) != set(place):
        raise GenError(f"图纸上应当有 12 个框，读到 {sorted(size)} 和 {sorted(place)}")
    k, w, h = 3.55, 236, 162                                                        # 一格几个像素；A2 图纸的宽和高，单位是格
    role = {"supply": "hot", "chip_power": "hot", "chip_pins": "comb", "memory": "mem", "card": "mem", "clock_reset": "seq"}
    short = {"chip_power": "芯片的电源脚", "chip_pins": "芯片的引脚", "memory": "flash 和 PSRAM", "clock_reset": "时钟、复位、DONE", "buttons": "按键和灯", "expansion": "扩展口和排针"}
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w * k:.0f} {h * k:.0f}" width="{w * k:.0f}" height="{h * k:.0f}" role="img" aria-label="图纸上的十二个框">',
         f'<rect class="f-paper" x="1" y="1" width="{w * k - 2:.0f}" height="{h * k - 2:.0f}" rx="4"/>']
    for name, (x, y) in place.items():
        a, b, title = size[name]
        r = role.get(name, "io")
        title = short.get(name, title)
        o.append(f'<rect class="f-{r}" x="{x * k:.1f}" y="{y * k:.1f}" width="{a * k:.1f}" height="{b * k:.1f}" rx="4" stroke-width="1.2"/>')
        o.append(f'<text class="f-ink" x="{(x + a / 2) * k:.1f}" y="{(y + b / 2) * k + 2:.1f}" text-anchor="middle" font-size="14" font-weight="650">{escape(title)}</text>'
                 f'<text class="f-ink2" x="{(x + a / 2) * k:.1f}" y="{(y + b / 2) * k + 19:.1f}" text-anchor="middle" font-size="11.5" font-family="var(--mono)">{name}</text>')
    pg.stats["fig"] += 1
    return markup.figure(pg, "".join(o) + "</svg>", cap, cls="draw", ident="sch_sheet", src="照 g1/sheet.py")


# ───────────────────────── 数据图、部件的数据 ─────────────────────────
@gen("schematic_plot")
def plot(pg, pos, kw, cap):
    """@gen schematic_plot 名字 :: 图注　　名字见 sch_plots.PLOTS"""
    command, draw = sch_plots.PLOTS[pos[0]]
    svgs, head, rows = draw(lab(command))
    return chart_figure(pg, svgs, say_in(cap), head, rows, ident=f"sch_{pos[0]}", src="自己的程序算的")


@gen("schematic_data")
def data(pg, pos, kw, cap):
    """给两个部件用的表：用电、稳压器、几种引脚的电阻。"""
    read = lambda f: [dict(zip(h, [float(v) if re.fullmatch(r"[\d.]+", v) else v for v in r.split(",")]))                          # noqa: E731
                      for t in [[x for x in (SCH / "data" / f).read_text(encoding="utf-8").splitlines() if x and not x.startswith("#")]] for h in [t[0].split(",")] for r in t[1:]]
    regs = [{k: r[k] for k in ("name", "volt", "package", "theta", "imax", "vmax", "drop", "tj")} for r in read("regulators.csv")]
    for r in regs:                                                                  # "300:0.2 600:0.4" 变成 [[300, 0.2], [600, 0.4]]，和 budget.py 一样
        r["drop"] = [[float(x) for x in p.split(":")] for p in r["drop"].split()]
    loads = [{k: r[k] for k in ("rail", "name", "typ", "max")} for r in read("loads.csv")]
    return data_block("schematic-data", {"loads": loads, "regs": regs, "pads": [{"name": r["name"], "pad": r["pad"]} for r in read("pads.csv")], "farads": lab("startup.py")["farads"]})


# ───────────────────────── 正文里的数 ─────────────────────────
FACTS: dict[str, str] = {}


def facts() -> dict[str, str]:
    """正文里会随电路变化的数，都从程序和网表来。"""
    if FACTS:
        return FACTS
    net = (ROOT / "pcb/g1/out/g1.net").read_text(encoding="utf-8")
    parts, nets = len(re.findall(r"\(comp\s+\(ref ", net)), len(re.findall(r"\(net\s+\(code ", net))
    book, w = lab("budget.py"), lab("budget.py --TA 40 --VIN 5.5")["tree"]                   # 5.50 V：USB 2.0 的 VBUS Max Limit 通知
    b, small = book["tree"], lab("budget.py --TA 40 --VIN 5.5 --U5 TLV75533PDBV")["tree"]
    idle = sum(r["typ"] for r in book["loads"] if r["name"].startswith("USB 桥") or r["rail"] == "5 V")                   # 1.2 V 不来的时候，还有电的
    need = {r[0]: r for r in lab("budget.py --carry 1")["rows"]}
    rules = lab("rules.py")
    start, plain, cap = lab("startup.py"), lab("startup.py --SWITCH 0"), lab("cap.py")["worst"]
    c33, (near, far) = start["farads"]["3.3"], start["rush"]
    dac = lab("dac.py")
    pads = {t.split(",")[0]: t.split(",")[1] for t in (SCH / "data/pads.csv").read_text(encoding="utf-8").splitlines()[2:]}
    white = {ma: lab(f"dac.py --PAD {next(v for n, v in pads.items() if f'，{ma} mA' in n)}")["rows"][3][1] for ma in (30, 4)}         # 换上自己的芯片
    grow = lab("rules.py --grow")
    done = next((s["parts"] for s in grow if not s["bad"]), None)
    if done is None:
        raise GenError("搭到最后检查单也没有空。g1 多了器件，而 pcb/sch/data/steps.txt 里没有它？")
    FACTS.update({"parts": str(parts), "nets": str(nets), "rules": str(len(rules)), "first": str(len(grow[0]["bad"])), "boot": str(done),
                  "typ": f"{b['typ']['USB']:.0f}", "max": f"{b['max']['USB']:.0f}", "u5": f"{b['max']['3.3 V']:.0f}", "sot": f"{need['TLV75533PDBV'][4]:.0f}", "wson": f"{need['TLV75533PDRV'][4]:.0f}",
                  "sot_t": f"{small['max']['U5'][1]:.0f}", "wson_t": f"{w['max']['U5'][1]:.0f}", "worst_w": f"{w['max']['U5'][0]:.2f}", "c33": f"{c33 * 1e6:.1f}", "inrush": f"{c33 * 1.9e3 * 1000:.0f}", "wild": f"{c33 * 44e3:.1f}",
                  "bare": f"{cap['芯片旁边什么也没有'][0]:.0f}", "near": f"{cap['加两只 100 nF'][0]:.0f}", "white": f"{dac['rows'][3][1]:.2f}", "white30": f"{white[30]:.2f}", "white4": f"{white[4]:.2f}", "white_ma": f"{3 * dac['white']:.0f}",
                  "idle": f"{idle:.0f}", "on5": f"{start['on5'] * 1e6:.1f}", "near5": f"{near * 1e6:.0f}", "far5": f"{far * 1e6:.0f}", "rush": f"{(near + far) * 1e6:.0f}", "rush0": f"{sum(plain['rush']) * 1e6:.0f}"})
    return FACTS


def say_in(text: str) -> str:
    def put(m):
        if m[1] not in facts():
            raise GenError(f"没有 {m[1]} 这个数；有的是 {' '.join(facts())}")
        return facts()[m[1]]
    return re.sub(r"<<(\w+)>>", put, text)


@gen("schematic_say")
def say(pg, pos, kw, cap):
    """@gen schematic_say :: 板上一共 <<parts>> 个器件……"""
    return f"<p>{markup.inline(say_in(cap), pg)}</p>"

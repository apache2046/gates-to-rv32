"""cache（上）的数据图。数字全部来自 labs/cache1 里 make 出来的运行结果（有缓存）。"""
import json
import math
import re
from html import escape
from pathlib import Path

import chart
import markup
from genlib import GenError, chart_figure, gen, need, run, table

LAB = "labs/cache1"
RESULTS = Path(__file__).resolve().parents[2] / "cpu/sys/results"      # 处理器上的数：cpu/sys 里 make numbers 写出来的
CORE = "cpu/sys · make numbers"


def core(name: str):
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))


def geomean(v) -> float:
    v = list(v)
    return math.exp(sum(map(math.log, v)) / len(v))


def claim(ok: bool, what: str) -> None:
    """正文说了这句话，数字就得支持它；对不上就让构建失败"""
    if not ok:
        raise GenError(f"正文的说法和现在的数对不上：{what}")
ZH = {"i": "取指", "d": "读写"}


def kb(n: int) -> str:
    return f"{n // 1024} KB" if n >= 1024 else f"{n} B"


# ───────────────────────── 处理器上的数 ─────────────────────────
LATS = (1, 10, 30)
SHOWN = [("coremark", "CoreMark"), ("sort", "快速排序"), ("dhrystone", "Dhrystone"), ("list", "打乱的链表"), ("copy", "抄内存")]


@gen("cache1_slow")
def slow(pg, pos, kw, cap):
    got = {(r["program"], r["lat"]): r["cpi"] for r in core("ladder") if r["step"] == "+C"}
    mean = {lat: geomean(v for (_, k), v in got.items() if k == lat) for lat in LATS}
    claim(10.5 < mean[30] / mean[1] < 11.5, "latency 从 1 到 30，慢 11 倍")
    fig = chart.group_col([zh for _, zh in SHOWN], [(f"latency = {lat}", [got[p, lat] for p, _ in SHOWN]) for lat in LATS],
                          title="没有 cache 时，平均每条指令几个周期（CPI）", digits=1, pw=640)
    rows = [[zh] + [f"{got[p, lat]:.2f}" for lat in LATS] for p, zh in SHOWN] + [["12 个程序的几何平均"] + [f"{mean[lat]:.2f}" for lat in LATS]]
    return chart_figure(pg, [fig], cap, ["", *[f"latency {lat}" for lat in LATS]], rows, ident="cache1_slow", src=CORE)


@gen("cache1_gain")
def gain(pg, pos, kw, cap):
    """同一个 I-cache：第一个加上去，和最后一个加上去"""
    lad = {(r["step"], r["program"], r["lat"]): r["cycles"] for r in core("ladder")}
    wo = {(r["without"], r["program"], r["lat"]): r["cycles"] for r in core("without")}
    progs = sorted({p for _, p, _ in lad})
    first = [geomean(lad["+C", p, lat] / lad["+I-cache", p, lat] for p in progs) for lat in LATS]
    last = [geomean(wo["没有 I-cache", p, lat] / wo["完整", p, lat] for p in progs) for lat in LATS]
    claim(1.1 < first[0] < 1.25 and 2 < first[1] < 2.3 and 5 < last[1] < 5.7 and 12 < last[2] < 13.5, "I-cache 的两组倍数")
    rows = [["只有 M 和 C 扩展，先加 I-cache"] + [f"{x:.2f} 倍" for x in first], ["别的都有了，最后加 I-cache"] + [f"{x:.2f} 倍" for x in last]]
    return table(["速度是没有它的几倍（12 个程序的几何平均）", *[f"latency {lat}" for lat in LATS]], rows, ".rrr")


@gen("cache1_core_amat")
def core_amat(pg, pos, kw, cap):
    """模拟器的 miss × 16 个周期，和处理器上量出来的比"""
    data = {(r["shape"], r["program"]): r for r in core("icache")}
    sim = {(s, w): cold + room + clash for s, w, cold, room, clash in _three("dhrystone", "i", "1K,2K,4K", "1,2,4")}
    base = data["16 KiB 2 路 16B", "dhrystone"]
    rows = []
    for k, w in ((1, 1), (1, 2), (1, 4), (2, 1), (2, 2)):
        r = data[f"{k} KiB {w} 路 16B", "dhrystone"]
        n, extra = r["instructions"], r["cpi"] - base["cpi"]
        est, each = 16 * sim[k * 1024, w] / n, extra * n / (r["ic_miss"] - base["ic_miss"])
        claim(9 <= each < 10, "每次 miss 多花 9 – 10 个周期")
        claim(1.38 < est / extra < 1.9, f"估计比实测高四成到将近九成（{k} KB {w} 路是 {est / extra:.2f} 倍）")
        rows.append([f"{k} KB，" + ("直接映射" if w == 1 else f"{w} 路"), f"{1000 * sim[k * 1024, w] / n:.1f}", f"{1000 * r['ic_miss'] / n:.1f}", f"{est:.2f}", f"{extra:.2f}", f"{each:.1f}"])
    x = core("linux")
    claim(120 < 1000 * x["ic_miss"] / x["instructions"] < 130 and 9 < x["why"]["fetch"] / x["ic_miss"] < 9.3 and 1.1 < x["why"]["fetch"] / x["instructions"] < 1.2, "启动 Linux 的取指")
    return table(["I-cache", "miss，模拟器", "miss，处理器", "多花的 CPI，估计", "多花的 CPI，实测", "每次 miss，周期"], rows, ".rrrrr")


# ───────────────────────── 访存轨迹 ─────────────────────────
def _panel(x0: int, y0: int, title: str, out: str, segs_label: bool = True) -> tuple[list[str], int, list]:
    """locality.py --bins 的输出 → 一块图。返回（SVG 片段，高度，每段的地址范围）"""
    lines = out.split("\n")
    head = next(i for i, t in enumerate(lines) if re.fullmatch(r"\d+ \d+ \d+", t))
    first, last, height = map(int, lines[head].split())
    segs, paths = [], {"r": [], "w": []}
    for t in lines[head + 1:]:
        p = t.split()
        if p[:1] == ["seg"]:
            segs.append((p[1], p[2], int(p[3]), int(p[4])))
        elif len(p) == 4 and p[0] in "rw":
            paths[p[0]].append(f"M{x0 + int(p[1])},{y0 + int(p[2])}h1.3v{int(p[3])}h-1.3z")
    o = [f'<text class="c-title" x="{x0}" y="{y0 - 12}">{escape(title)}</text>']
    for lo, hi, top, h in segs:
        o.append(f'<rect x="{x0}" y="{y0 + top}" width="722" height="{h}" style="fill:var(--paper2)"/>')
        if segs_label:
            o.append(f'<text class="c-tick" x="{x0 - 8}" y="{y0 + top + 10}" text-anchor="end">{hi}</text>')
            o.append(f'<text class="c-tick" x="{x0 - 8}" y="{y0 + top + h}" text-anchor="end">{lo}</text>')
    for k, cls in (("r", "c-f1"), ("w", "c-f2")):
        if paths[k]:
            o.append(f'<path class="{cls}" d="{"".join(paths[k])}"/>')
    o.append(f'<text class="c-tick" x="{x0}" y="{y0 + height + 16}">第 {first:,} 条指令</text>')
    o.append(f'<text class="c-tick" x="{x0 + 722}" y="{y0 + height + 16}" text-anchor="end">第 {last:,} 条</text>')
    return o, height, [(lo, hi) for lo, hi, _, _ in segs]


@gen("cache1_locality")
def locality(pg, pos, kw, cap):
    data = run("make -s bins P=sort KIND=d", LAB).out
    code = run("make -s bins P=coremark KIND=i TO=200000", LAB).out
    o, h1, _ = _panel(92, 40, "快速排序的读（蓝）和写（橙）", data)
    p, h2, _ = _panel(92, 40 + h1 + 74, "CoreMark 前 20 万条指令的取指", code)
    h = 40 + h1 + 74 + h2 + 26
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 830 {h}" width="830" height="{h}" role="img" '
           f'aria-label="两个程序的访存轨迹">' + "".join(o + p) + "</svg>")
    return markup.figure(pg, svg, cap, cls="chart", ident="cache1_locality", src="实测数据 · make picture", zoom=False)


# ───────────────────────── 三种 miss ─────────────────────────
def _three(prog: str, kind: str, sizes: str, ways: str) -> list[tuple[int, int, int, int, int]]:
    out = run(f"make -s three P={prog} KIND={kind} SIZE={sizes} WAYS={ways}", LAB).out
    rows = re.findall(r"^\s*(\d+) 字节，每行\s+\d+，(\d+) 路：miss\s+\d+\s+冷\s+(\d+)\s+容量\s+(\d+)\s+冲突\s+(\d+)", out, re.M)
    if not rows:
        raise GenError(f"three 没有输出：{out[-400:]}")
    return [tuple(map(int, r)) for r in rows]


@gen("cache1_three")
def three(pg, pos, kw, cap):
    code = _three("dhrystone", "i", "1K,2K,4K", "1,2,4")
    data = _three("sort", "d", "512,1K,2K,4K", "1,2,4")
    charts, rows = [], []
    for title, got in (("Dhrystone 的取指", code), ("快速排序的读写", data)):
        charts.append(chart.stack_hbar([(f"{kb(s)}，{w} 路", [cold, clash, room]) for s, w, cold, room, clash in got],
                                       ["冷", "冲突", "容量"], title=title, unit=" 次", digits=0, w=404, bar=14, gap=8))
        rows += [[title, f"{kb(s)}，{w} 路", f"{cold:,}", f"{room:,}", f"{clash:,}", f"{cold + room + clash:,}"] for s, w, cold, room, clash in got]
    return chart_figure(pg, charts, cap, ["程序", "cache", "冷", "容量", "冲突", "一共"], rows, ident="cache1_three", align="..rrrr")


@gen("cache1_shift")
def shift(pg, pos, kw, cap):
    """整个程序往后挪几个字节：给每个取指地址加一个常数"""
    out = run("make -s shift P=dhrystone KIND=i SIZE=1K", LAB).out
    got = re.findall(r"1 路(?:，挪\s+(\d+) 字节)?：miss\s+(\d+)\s+冷\s+(\d+)\s+容量\s+(\d+)\s+冲突\s+(\d+)", out)
    if len(got) != 8:
        raise GenError(f"shift 的输出看不懂：{out[-400:]}")
    got = [tuple(int(x or 0) for x in r) for r in got]
    fig = chart.stack_hbar([(f"往后挪 {s:>2} 个字节" if s else "原样", [cold, clash, room]) for s, _, cold, room, clash in got],
                           ["冷", "冲突", "容量"], title="Dhrystone 的取指，1 KB、直接映射", unit=" 次", digits=0, w=640, bar=14, gap=8)
    rows = [[f"挪 {s} 字节" if s else "原样", f"{cold:,}", f"{room:,}", f"{clash:,}", f"{m:,}"] for s, m, cold, room, clash in got]
    return chart_figure(pg, [fig], cap, ["", "冷（碰过的行数）", "容量", "冲突", "一共"], rows, ident="cache1_shift", align=".rrrr")


# ───────────────────────── 启动 Linux 的扫描 ─────────────────────────
def _sweep(cmd: str) -> tuple[int, dict, dict]:
    """返回（指令数，{(i/d, 容量, 行长, 路数): miss}，{(i/d, 行长): 第一次碰到的行数}）"""
    out = run(cmd, LAB).out
    n = int(need(out, r"^指令 (\d+)", int))
    miss = {(k, int(s), int(ln), int(w)): int(m) for k, s, ln, w, m in re.findall(r"^([id]) (\d+) (\d+) (\d+) \d+ (\d+)$", out, re.M)}
    first = {(k, int(ln)): int(m) for k, ln, m in re.findall(r"^([id]) first (\d+) (\d+)$", out, re.M)}
    return n, miss, first


SIZES = [1024, 2048, 4096, 8192, 16384, 32768, 65536]


@gen("cache1_linux")
def linux(pg, pos, kw, cap):
    n, miss, _ = _sweep("make -s sweep-linux")
    charts, rows = [], []
    for k, title in (("i", "I-cache：每千条指令 miss 几次"), ("d", "D-cache：每千条指令 miss 几次")):
        vals = [[1000 * miss[k, s, 16, w] / n for s in SIZES] for w in (1, 2, 4)]
        charts.append(chart.heat([f"{w} 路" if w > 1 else "直接映射" for w in (1, 2, 4)], [kb(s) for s in SIZES], vals, title=title, xlabel="容量（每行 16 字节）", cw=46, rh=30))
        rows += [[title[:7], f"{w} 路"] + [f"{1000 * miss[k, s, 16, w] / n:.1f}" for s in SIZES] for w in (1, 2, 4)]
    return chart_figure(pg, charts, cap, ["", "相联度", *[kb(s) for s in SIZES]], rows, ident="cache1_linux", align=".." + "r" * len(SIZES), src="启动 Linux，4530 万条指令")


SPEC = {("i", 4096): (27.0, 23.4, 23.0), ("i", 32768): (5.0, 1.8, 0.9), ("d", 4096): (48.0, 38.7, 35.4), ("d", 32768): (22.3, 19.1, 18.2)}


@gen("cache1_spec")
def spec(pg, pos, kw, cap):
    """和公开的 SPECint2000 数字对照"""
    n, miss, _ = _sweep("make -s sweep-linux")
    m, cm, _ = _sweep("make -s sweep P=coremark")
    rows = []
    for (k, size), pub in SPEC.items():
        for w, p in zip((1, 2, 4), pub):
            rows.append([f"{'取指' if k == 'i' else '读写'}，{kb(size)}，{'直接映射' if w == 1 else f'{w} 路'}", f"{p:.1f}",
                         f"{1000 * miss[k, size, 64, w] / n:.1f}", f"{1000 * cm[k, size, 64, w] / m:.2f}"])
    return table(["每千条指令 miss 几次，每行 64 字节", "SPECint2000（公开数字）", "启动 Linux", "CoreMark"], rows, ".rrr")


@gen("cache1_line")
def line(pg, pos, kw, cap):
    n, miss, first = _sweep("make -s sweep-linux")
    lines = [8, 16, 32, 64, 128]
    both = (("i", "取指"), ("d", "读写"))
    charts = [chart.line_chart([(name, [miss[k, 8192, b, 2] / 1e6 for b in lines]) for k, name in both],
                               [f"{b}" for b in lines], title="miss 多少百万次", xlabel="一行几个字节", pw=240, h=250),
              chart.line_chart([(name, [miss[k, 8192, b, 2] * b / 1e6 for b in lines]) for k, name in both],
                               [f"{b}" for b in lines], title="从存储器搬了多少 MB", xlabel="一行几个字节", pw=240, h=250)]
    rows = [[f"{b} 字节", f"{miss['i', 8192, b, 2]:,}", f"{miss['d', 8192, b, 2]:,}", f"{first['d', b]:,}",
             f"{first['i', b]:,}", f"{miss['i', 8192, b, 2] * b / 1e6:.1f}", f"{miss['d', 8192, b, 2] * b / 1e6:.1f}"] for b in lines]
    return chart_figure(pg, charts, cap, ["每行", "取指 miss", "读写 miss", "读写第一次碰到的行", "取指第一次碰到的行", "取指搬的 MB", "读写搬的 MB"], rows,
                        ident="cache1_line", align=".rrrrrr", src="启动 Linux，4530 万条指令")


# ───────────────────────── 硬件：重放轨迹，和公式比 ─────────────────────────
def _replay(c: str, lat: int, prog: str = "dhrystone") -> dict:
    out = run(f"make -s replay P={prog} C={c} LAT={lat}", LAB).out
    m = re.search(r"：(\d+) 条指令，取 (\d+) 个字，miss (\d+) 次，用了 (\d+) 个周期", out)
    if not m:
        raise GenError(out[-600:])
    n, words, miss, cycles = map(int, m.groups())
    return {"n": n, "words": words, "miss": miss, "cycles": cycles, "avg": cycles / words}


@gen("cache1_amat")
def amat(pg, pos, kw, cap):
    lats = [1, 10, 30]
    rows = []
    for c, zh in (("icache_dm", "直接映射"), ("icache_2way", "两路")):
        for lat in lats:
            r = _replay(c, lat)
            rate = r["miss"] / r["words"]
            est = 1 + rate * (6 + lat)
            if abs(est / r["avg"] - 1) > 0.001:
                raise GenError(f"{c} latency {lat}：公式 {est:.4f}，实测 {r['avg']:.4f}，正文说差不到千分之一")
            rows.append([f"{zh}，latency {lat}", f"{r['miss']:,} / {r['words']:,}", f"{100 * rate:.2f}%", str(6 + lat), f"{est:.3f}", f"{r['avg']:.3f}"])
    r = _replay("icache_dm", 10)
    rate = r["miss"] / r["words"]
    text = (f"<p>Dhrystone 在 1 KB 直接映射的 cache 上，每取 100 个字 miss {100 * rate:.2f} 次。latency 是 10 的时候，每次 miss 多花 6 + 10 = 16 个周期。"
            f"所以平均是 1 + {rate:.4f} × 16 = {1 + rate * 16:.2f} 个周期。实测呢？</p>")
    return text + table(["", "miss / 取的字", "miss 率", "miss 多等", "公式算出来", "硬件实测"], rows, ".rrrrr")


@gen("cache1_time")
def time_(pg, pos, kw, cap):
    """周期数除以频率：两份 cache 跑完同一段取指各要多久"""
    size = run("make -s size", LAB).out
    mhz = {c: need(size, rf"^{c} .*最高 ([\d.]+) MHz") for c in ("icache_dm", "icache_2way")}
    lats = [1, 10, 30]
    rows, series = [], []
    for c, zh in (("icache_dm", "直接映射"), ("icache_2way", "两路")):
        t = [_replay(c, lat)["cycles"] / mhz[c] / 1000 for lat in lats]
        series.append((f"{zh}（{mhz[c]:.1f} MHz）", t))
        rows.append([zh, f"{mhz[c]:.1f}"] + [f"{_replay(c, lat)['cycles']:,}" for lat in lats] + [f"{x:.3f}" for x in t])
    fig = chart.group_col([f"latency = {lat} 个周期" for lat in lats], series, title="Dhrystone 这一段取指要多少毫秒", unit=" ms", digits=1, pw=560)
    return chart_figure(pg, [fig], cap, ["", "MHz", *[f"周期数（{lat}）" for lat in lats], *[f"毫秒（{lat}）" for lat in lats]], rows, ident="cache1_time",
                        align=".r" + "r" * 6)


@gen("cache1_choice")
def choice(pg, pos, kw, cap):
    """练习“直接映射还是两路”的答案：两个程序，三种存储器"""
    size = run("make -s size", LAB).out
    mhz = {c: need(size, rf"^{c} .*最高 ([\d.]+) MHz") for c in ("icache_dm", "icache_2way")}
    rows = []
    for prog, zh in (("dhrystone", "Dhrystone"), ("coremark", "CoreMark")):
        ms = {}
        for c in mhz:
            for lat in (10, 30):
                ms[c, lat] = _replay(c, lat, prog)["cycles"] / mhz[c] / 1000
            r = _replay(c, 10, prog)
            ms[c, "ns"] = (r["words"] + 6 * r["miss"]) / mhz[c] / 1000 + r["miss"] * 100e-6        # 固定 100 ns，不随时钟变
        for key, what in ((10, "latency 固定 10 个周期"), (30, "latency 固定 30 个周期"), ("ns", "延迟固定 100 ns")):
            a, b = ms["icache_dm", key], ms["icache_2way", key]
            rows.append([f"{zh}，{what}", f"{a:.2f} ms", f"{b:.2f} ms", ("直接映射" if a < b else "两路") + f"，快 {100 * (max(a, b) / min(a, b) - 1):.0f}%"])
    return table(["", "直接映射", "两路", "谁快"], rows, ".rrr")


def _percent(ratio: float, digits: int = 0) -> str:
    """+12%、−3%；四舍五入以后是 0 的，不带正负号"""
    s = f"{100 * (ratio - 1):+.{digits}f}"
    return (s.lstrip("+-") if float(s) == 0 else s.replace("-", "−")) + "%"


@gen("cache1_policy")
def policy(pg, pos, kw, cap):
    """两道替换策略练习的答案：在真实程序上比"""
    which = kw.get("which", "fifo")
    cases = [("dhrystone", "i", "1K", 2, "Dhrystone 取指"), ("coremark", "i", "1K", 2, "CoreMark 取指"), ("sort", "d", "1K", 2, "快速排序的读写"),
             ("matmul", "d", "2K", 2, "矩阵乘法的读写"), ("list", "d", "4K", 2, "打乱的链表")]
    rows = []
    for prog, kind, sz, ways, zh in cases:
        out = run(f"make -s policy P={prog} KIND={kind} SIZE={sz} WAYS={ways} SOL=1", LAB).out
        lru, fifo = need(out, r"LRU +miss +(\d+)", int), need(out, r"FIFO +miss +(\d+)", int)
        miss, moved = need(out, r"预取 +miss +(\d+)", int), need(out, r"预取 +miss +\d+，搬了 +(\d+) 行", int)
        name = f"{zh}，{sz[:-1]} KB、{ways} 路"
        if which == "fifo":
            rows.append([name, f"{lru:,}", f"{fifo:,}", _percent(fifo / lru, 1)])
        else:
            rows.append([name, f"{lru:,}", f"{miss:,}", _percent(miss / lru), f"{moved:,}", _percent(moved / lru)])
    if which == "fifo":
        return table(["", "LRU 的 miss", "FIFO 的 miss", "差多少"], rows, ".rrr")
    return table(["", "没有预取的 miss", "预取之后的 miss", "", "预取之后搬的行", ""], rows, ".rrrrr")

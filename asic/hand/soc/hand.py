"""整颗处理器的“手工”一侧：摆放、时钟树、平面规划由这里的程序和写在里面的决定来做，工具只负责起草、检查和布线。

    c = Chip.start("h1", net="…/rv32_top.nl.v", util=0.75)     工具的全局摆放起草（时钟当成理想的，不修任何东西），读回坐标
    c.clock_tree()                                             自己的时钟树：按位置给触发器分组，一组一个门控单元，顶上只有一两级
    c.refine(moves=40_000_000)                                 局部搜索，缩短全部的线
    c = c.repair("h1_a", ["design", "hold"])                   工具只出主意：哪里该换大小、该插缓冲器；插完的单元由我们重新摆，不用它的摆合法
    r = F.place(c.case("h1_done")); r = F.route(…)             照这些坐标交给 flow.py：修 hold、布线、九个 corner

坐标的单位：行、格（2.72 µm、0.46 µm），从摆单元的区域左下角数起。
"""
from __future__ import annotations

import copy
import math
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "asic/hand/lib"), str(ROOT / "tools")]
import cellnet as C  # noqa: E402
import flow as F  # noqa: E402
import judge as J  # noqa: E402
import netsta  # noqa: E402
import pdks  # noqa: E402
import pnr  # noqa: E402
from gds_read import read_def, read_lef  # noqa: E402
from place import lef_pins  # noqa: E402
from pnr import ROW, SITE, widths  # noqa: E402

MX, MY = 12, 4                                                 # 芯片边到第一行：几格、几行
CAP = 0.17                                                     # 估线用：每 µm 多少 fF
HD = "sky130_fd_sc_hd__"
ORIENT = {(0, 0): "R0", (0, 1): "MY", (1, 0): "MX", (1, 1): "R180"}


def short(c: dict) -> str:
    return pdks.short_of(C.PDK, c["type"])


def pin_cap(kind: str, pin: str) -> float:
    """库里写的引脚电容，fF。"""
    return next(1000 * q["capacitance"] for q in C.INFO[kind]["pins"] if q["name"] == pin)


def binary() -> str:
    src, exe = HERE / "refine.cpp", HERE / "build" / "refine"
    if not exe.exists() or exe.stat().st_mtime < src.stat().st_mtime:
        exe.parent.mkdir(exist_ok=True)
        subprocess.run(["c++", "-O3", "-std=c++17", "-o", str(exe), str(src)], check=True)
    return str(exe)


def rf_sdc(p: str = "u_core.u_regs.rf.", out: str = "g_w") -> str:
    """手工寄存器堆要多说的几句约束。
    ① 一位是两个咬在一起的门，时序工具看见的是一个环，要剪开。剪在 q 的反馈脚上：读口接的是 n，
       n 最慢的那条路（写 0：先等 q 翻下去，再从反馈脚回到 n）就还在。剪在 n 上，这条路会不声不响地消失。
    ② 这个周期正在写的字，读口的值没有人要，走的是转发（verify.py forward 有证明）；下一个周期才会真的读它。
       所以从 n 往下按两个周期查 setup，不是干脆不查；hold 不用查。
    ③ 写脉冲 g 是 grp = !(clk | 没选中这一组) 再和 lo = 选中这一个 相与。只许时钟让它动：
         clk 变低以前，地址和使能早已稳住；clk 变高、脉冲关掉以后，地址和写数据才许变。
       这里没有锁存器单元，工具不会自己查，用 set_data_check 一条一条说出来。
       保持的那一半默认和前一个时钟沿比，要用 -1 的 multicycle 挪回同一个沿，不然这个检查永远通过。
    out：最后推写脉冲的是谁。后面另加了缓冲器的（nets.py 的 +sb），写数据要和缓冲器的输出比，写 s_w。"""
    g, w = f"[get_cells {{{p}grp_k*}}]", f"[get_cells {{{p}g_w*}}]"
    return "\n".join([
        f"foreach i [get_cells {{{p}q_w*}}] {{ set_disable_timing -from B1 -to Y $i }}",
        f"set_multicycle_path 2 -setup -through [get_pins {{{p}n_w*/Y}}]", f"set_false_path -hold -through [get_pins {{{p}n_w*/Y}}]",
        f"foreach i {g} {{ set_disable_timing -from B -to Y $i; set n [get_full_name $i]; set_data_check -fall_from [get_pins $n/A] -to [get_pins $n/B] -setup 0; set_data_check -rise_from [get_pins $n/A] -to [get_pins $n/B] -hold 0 }}",
        f"foreach i {w} {{ set_disable_timing -from B -to X $i; set n [get_full_name $i]; set_data_check -rise_from [get_pins $n/A] -to [get_pins $n/B] -setup 0; set_data_check -fall_from [get_pins $n/A] -to [get_pins $n/B] -hold 0 }}",
        f"for {{set w 1}} {{$w < 32}} {{incr w}} {{ for {{set b 0}} {{$b < 32}} {{incr b}} {{ foreach c {{n q}} {{ "
        f"set_data_check -fall_from [get_pins {p}{out}$w/X] "
        f"-to [get_pins {p}${{c}}_w${{w}}_b$b/A1] -hold 0 }} }} }}",
        f"set_multicycle_path -1 -hold "
        f"-to [get_pins {{{p}n_w*/A1 {p}q_w*/A1}}]",
        f"set_multicycle_path 1 -setup -to [get_pins {{{p}grp_k*/B {p}g_w*/B}}]",
        f"set_multicycle_path -1 -hold -to [get_pins {{{p}grp_k*/B {p}g_w*/B}}]"]) + "\n"


def latch_sdc() -> str:
    """寄存器堆写成 RTL、由工具综合成锁存器单元的时候，要多说的一句：和 rf_sdc 的 ② 是同一件事。
    正在写的字，这个周期没有人读（verify.py forward），所以穿过锁存器再读出来的路给两个周期。别的检查锁存器单元自己带着，工具都认识。"""
    return """set latches {}
foreach c [get_cells *] {
    if {[string match *__dlxt* [get_property $c ref_name]]} {
        foreach p [get_pins -of_objects $c] { if {[get_property $p direction] eq "output"} { lappend latches $p } }
    }
}
if {[llength $latches] != 992} { error "找到 [llength $latches] 个锁存器，应当是 31 × 32 = 992 个" }
set_multicycle_path 2 -setup -through $latches
set_false_path -hold -through $latches
"""                                                            # 最后一句不能少：setup 放宽到两个周期，hold 会跟着挪后一个周期，凭空差出七八 ns


KINDS = {"写数据等脉冲关掉": ("min", "{p}n_w*/A1 {p}q_w*/A1"), "使能赶在脉冲以前": ("max", "{p}grp_k*/B"), "使能等脉冲关掉": ("min", "{p}grp_k*/B"), "地址赶在脉冲以前": ("max", "{p}g_w*/B"), "地址等脉冲关掉": ("min", "{p}g_w*/B")}


def strobe(name: str, p: str = "u_core.u_regs.rf.") -> dict:
    """布线以后，寄存器堆的写脉冲在九个 corner 下还差多少出事，ns。
    前五项是 rf_sdc 里那些 set_data_check 的余量；最后一项：脉冲一开，慢的那一边的两个门多久翻完，离脉冲关掉还剩多少。
    查最后一项时环剪在哪里很要紧：剪掉的那一段算成 0。所以查两遍，每遍把一对里的一个门换成没有反馈那一段的替身（邻章的 twin.py），只看另一个门。"""
    import json
    from concurrent.futures import ThreadPoolExecutor
    sys.path.insert(0, str(ROOT / "asic/hand/place"))
    import twin
    twin.HERE = F.HERE                                         # 替身的库文件写进自己的 build，不碰邻章的
    d = F.OUT / name
    twins = {c: twin.lib(c) for c in ("tt", "ss", "ff")}
    text = (d / "out.v").read_text(encoding="utf-8")
    for x in "nq":
        (d / f"cut_{x}.v").write_text(twin.net(text, lambda i, x=x: i.startswith(f"{p}{x}_w")), encoding="utf-8")
    case = json.loads((d / "case.json").read_text(encoding="utf-8"))
    out: dict[str, dict] = {}

    def one(w: str, c: str) -> None:
        base = [f"read_liberty {F.lib(c)}", "read_verilog out.v", "link_design rv32_top", "source {sdc}", "set_propagated_clock [all_clocks]", f"read_spef {w}.spef", F.WORST]
        (d / "loop.sdc").write_text(F.sdc({**case, "sdc": ""}), encoding="utf-8")
        a = [x.format(sdc="core.sdc") if x.startswith("source") else x for x in base] + [f'puts "M {k} [worst -path_delay {way} -to [get_pins {{{pins.format(p=p)}}}]]"' for k, (way, pins) in KINDS.items()]
        b = {}
        for cut, see in (("q", "n"), ("n", "q")):
            b[see] = [f"read_liberty {twins[c]}"] + [x.format(sdc="loop.sdc") if x.startswith("source") else x.replace("out.v", f"cut_{cut}.v") for x in base]
            b[see].append(f"set m 0; foreach x [get_pins {{{p}{see}_w*/Y}}] {{ foreach e {{rise fall}} {{ set v [get_property $x arrival_max_$e]; if {{$v != \"INF\" && $v > $m}} {{ set m $v }} }} }}; puts \"M settle_{see} $m\"")
        r = {}
        for tag, t in (("a", a), ("n", b["n"]), ("q", b["q"])):
            (d / f"strobe_{w}_{c}_{tag}.tcl").write_text("\n".join([*t, "exit"]) + "\n", encoding="utf-8")
            q = subprocess.run([str(J.STA if J.STA.exists() else J.VENV_STA), "-exit", "-no_splash", f"strobe_{w}_{c}_{tag}.tcl"], cwd=d, env=F.native_env(1), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
            r |= dict(re.findall(r"^M (\S+) (\S+)$", q.stdout, re.M))
            if tag != "a" and f"settle_{tag}" not in r or tag == "a" and len(r) < 5:
                raise RuntimeError(q.stdout[-500:] + q.stderr[-500:])
        r = {k: float(v) for k, v in r.items()}
        r["脉冲够不够长"] = case.get("period", 20.0) - max(r.pop("settle_n"), r.pop("settle_q"))
        out[f"{w}_{c}"] = r
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(lambda x: one(*x), F.NINE))
    return out


def rf_plan(rows: int, sites: int = 496, r0: int | None = None, s0: int = 0, inst: str = "u_core.u_regs.rf.", side: int = 31, mirror: bool = False, upside: bool = False) -> dict:
    """平面规划：邻章那块整齐的寄存器堆，左下角放在第 r0 行（不写就放在最上面）、第 s0 格，一个字一行，数据脚朝下；其余的地方留给别的单元。
    mirror：左右翻过来；upside：上下翻过来，数据脚朝上。整颗芯片的井抽头排成同样的几列，和它的列对齐。"""
    sys.path.insert(0, str(ROOT / "asic/hand/place"))
    import rf
    import rf_place
    m, _ = rf.build("aoi", "oai", "low", din="")
    a, _ = rf_place.word_rows(m, "qnr", "101", 0, side)
    w, wide = widths(), side + 8 * 58 + 1
    r0 = (rows - a.rows if r0 is None else r0) // 2 * 2                                         # 奇偶和它原来的一样，单元的上下翻转也就一样
    put = {i: (a.rows - 1 - r if upside else r, wide - s - w[m["cells"][i]["type"]] if mirror else s, 1 - f if mirror else f) for i, (r, s, f) in a.fixed.items()}
    cols = {s0 + (wide - s - 1 if mirror else s) for s in {s for _, s in a.taps} | {side + 8 * 58}}
    while min(cols) > 32:                                                                      # 阵列以外的地方，接着每 58 格一列
        cols.add(min(cols) - 58 if min(cols) >= 58 else 0)
    while max(cols) < sites - 32:
        cols.add(min(max(cols) + 58, sites - 1))
    return {"rows": rows, "sites": sites, "taps": [(r, s) for r in range(rows) for s in sorted(cols) if s < sites], "r0": r0, "fixed": {inst + i: (r0 + r, s0 + s, f) for i, (r, s, f) in put.items()}}


# ───────────── 换大小、插缓冲器用的表：ss 下，一个单元带多少负载，输出的边沿有多缓 ─────────────
SLOW = {c["name"]: c for c in C.library("ss")["cells"]}
FAMILY: dict[str, list[str]] = {}                              # 同一种功能的几个大小，从小到大
for _n, _c in C.INFO.items():
    if _c["drive"] is not None and _c["arcs"] and _c["kind"] in ("comb", "ff") and not re.search(r"__(lpflow|clk|dly|probe|bufbuf|bufinv|einv|ebuf)", _n):
        FAMILY.setdefault(_c["base"], []).append(_n)
FAMILY = {k: sorted(v, key=lambda n: (C.INFO[n]["area"], C.INFO[n]["drive"])) for k, v in FAMILY.items()}
BUFS = [HD + x for x in ("buf_1", "buf_2", "buf_4", "buf_6", "buf_8", "buf_12", "buf_16")]
OWN = re.compile(r"[sz]i?\d+$|y\d+xi?\d+$")                    # size_all、inputs 自己插的缓冲器
_slew: dict = {}


def slew(kind: str, out: str, load: float) -> float:
    """ss 下输出 out 的边沿，ns；输入的边沿当成 0.4。load：fF。"""
    if (kind, out) not in _slew:
        _slew[kind, out] = [t for a in SLOW[kind]["arcs"] if a["pin"] == out for k, t in a["tables"].items() if k.endswith("transition")]
    return max(netsta._on(netsta._at_load(t, load / 1000), 0.4) for t in _slew[kind, out])


QUICK = {c["name"]: c for c in C.library("ff")["cells"]}


def heavy(kind: str, out: str, load: float) -> bool:
    """带得太重：超过库里写的上限，或者流程自己的 200 fF，各留一成。"""
    top = next((p.get("max_capacitance") for p in C.INFO[kind]["pins"] if p["name"] == out), None)
    return load > 0.9 * min(1000 * (top or 9), 200)


def detour(wire: float) -> float:
    """布完线量过：短线和估的差不多，长线要绕路，实际的电容是半周长估出来的一倍半到两倍。"""
    return wire if wire < 35 else wire * (1 + min(0.8, (wire - 35) * 0.05))


def lag(kind: str, load: float) -> float:
    """ff 下，时钟单元从输入的上升沿到输出的上升沿要多久，ns。load：fF。"""
    c = QUICK[HD + kind]
    ts = [a["tables"]["cell_rise"] for a in c["arcs"] if a["related_pin"] in ("CLK", "A") and a["pin"] in ("GCLK", "X") and "cell_rise" in a["tables"]]
    return max(netsta._on(netsta._at_load(x, load / 1000), 0.25) for x in ts)


class Chip:
    def __init__(self, m: dict, rows: int, sites: int):
        self.m, self.rows, self.sites = m, rows, sites
        self.at: dict[str, tuple] = {}                         # 实例 → (行, 格, 翻不翻)
        self.fixed: set[str] = set()                           # 搜索时不许动的
        self.blocked: list[tuple] = []                         # (行, 从哪格, 到哪格)：井抽头、行尾的单元
        self.pins: dict[str, tuple] = {}                       # 引脚 → (x, y, 层, 宽, 高)，µm，从芯片左下角算
        self.weight: dict[int, float] = {}
        self.crowd = (0.0, 9.0)                                # refine 的 pins、cap
        self.crowded = [0.0, 0.0]
        self.pad: dict[str, int] = {}                          # 单元名 → 左右各空几格：脚多又挤的单元，挨着别人就接不出线
        self.args: dict = {}
        self.taps: list | None = None                          # 井抽头自己摆的时候：[(行, 格)]
        self.macros: dict[str, dict] = {}                      # 宏不参加搜索，它的脚当成钉在那里的引脚
        self.macro_xy: dict[tuple, tuple] = {}                 # (宏, 脚) → 从核心区左下角算起的坐标，µm

    # ── 起草 ──
    @classmethod
    def start(cls, name: str, net: str, plan: dict | None = None, **k) -> "Chip":
        """plan：平面规划，rf_plan() 的返回值。没有就让工具自己摆全部。"""
        if plan:
            k |= {"die": plan.get("die", ((plan["sites"] + 2 * MX) * SITE, (plan["rows"] + 2 * MY) * ROW)), "own_taps": plan["taps"]}
            k["fixed"] = {i: (s * SITE, r * ROW, ORIENT[(r % 2, f)]) for i, (r, s, f) in plan["fixed"].items()}
        keep = F.OUT / name / "from.v"                             # 综合完的网表留一份：版图做完要和它比，那时候 build/nets 里的可能已经换了
        keep.parent.mkdir(parents=True, exist_ok=True)
        keep.write_bytes(Path(net).read_bytes())
        k["from"] = str(keep)
        case = {"name": name, "net": net, "upto": "gpl", **k}
        r = F.place(case)
        if "error" in r:
            raise RuntimeError(r["error"])
        c = cls.load(F.folder(case), {a: b for a, b in k.items() if a not in ("fixed", "own_taps")})
        if plan:
            c.taps, c.fixed = plan["taps"], set(plan["fixed"])
            for i, at in plan["fixed"].items():
                assert c.at[i] == tuple(at), (i, c.at[i], at)
        return c

    @classmethod
    def load(cls, d: Path, args: dict) -> "Chip":
        de = read_def(d / "placed.def")
        x0, y0, x1, y1 = de.core
        c = cls(C.read(d / "placed.v", args.get("top", "rv32_top")), round((y1 - y0) / 1000 / ROW), round((x1 - x0) / 1000 / SITE))
        c.die = (de.die[2] / 1000, de.die[3] / 1000)
        w = widths()
        for x in args.get("macros", []):
            q, lef = c.m["cells"].pop(x["inst"]), read_lef(x["lef"]).macros
            c.macros[x["inst"]] = q
            for n, pin in lef[q["type"]].pins.items():
                if pin["use"] not in ("POWER", "GROUND"):
                    _, a, b, e, f = pin["rects"][0]
                    c.macro_xy[x["inst"], n] = (x["at"][0] + (a + e) / 2 - x0 / 1000, x["at"][1] + (b + f) / 2 - y0 / 1000)
        for i in [i for i, q in c.m["cells"].items() if re.search(r"__(tap|decap|fill)", q["type"])]:       # 抽头和行尾的单元不归我们摆
            del c.m["cells"][i]
        for i, q in de.insts.items():
            r, s = round((q.y - y0) / 1000 / ROW), round((q.x - x0) / 1000 / SITE)
            if i in c.m["cells"]:
                c.at[i] = (r, s, int(q.orient in ("FN", "S")))
            elif q.cell in w:
                c.blocked.append((r, s, s + w[q.cell]))
        for p, q in de.ports.items():
            for ly, a, b, e, f in q["rects"][:1]:
                if q["use"] not in ("POWER", "GROUND"):
                    c.pins[p] = ((a + e) / 2000, (b + f) / 2000, ly, (e - a) / 1000, (f - b) / 1000)
        c.args = {k: v for k, v in args.items() if k not in ("util", "aspect", "upto")}
        c.args["die"] = c.die
        return c

    def absorb(self, d: Path) -> "Chip":
        """工具改过网表以后，把新的网表、坐标读回来；钉住的、引脚、权重照旧。"""
        c = Chip.load(d, self.args)
        c.fixed = {i for i in self.fixed if i in c.at}
        for i in c.fixed:
            assert c.at[i] == self.at[i], f"{i} 说好不动的，却动了"
        c.pins, c.weight, c.args, c.taps, c._wire, c.crowd, c.turn, c.pad = self.pins, {}, self.args, self.taps, 0, self.crowd, getattr(self, "turn", 0), self.pad
        return c

    def repair(self, name: str, what: list[str], **k) -> "Chip":
        case = self.case(name, upto="repair", repair=what, dont_touch=sorted(self.fixed), **k)
        r = F.place(case)
        if "error" in r:
            raise RuntimeError(r["error"])
        c = self.absorb(F.folder(case))
        c.report = r
        return c

    # ── 换大小、插缓冲器 ──
    def loading(self, b: int, nets: dict, ports: dict, per: float = 0.21) -> tuple[float, float]:
        """（引脚的电容, 连线的电容），fF。per：半周长每 µm 折多少，绕路和耦合都算在里面。"""
        v = nets.get(b, [])
        cap = sum(pin_cap(self.m["cells"][i]["type"], q) for i, q in v if q in C.INS[short(self.m["cells"][i])])
        xy = [self.pin(i, q) for i, q in v] + ports.get(b, [])
        cap += 10 * sum(x == b for x, *_ in self.macro_bits()) if self.macros and b in ports else 0
        cap += 33.4 * any(b in p["bits"] for p in self.m["ports"].values() if p["direction"] == "output") if b in ports else 0
        return cap, per * (max(x for x, _ in xy) - min(x for x, _ in xy) + max(y for _, y in xy) - min(y for _, y in xy)) if xy else 0.0

    def size_all(self, lim: float = 0.7, shrink: bool = True, tag: str = "s") -> dict:
        """每个单元取带得动的最小号：ss 下边沿不许超过 lim。带不动的，换大一号，或者后面加一个缓冲器，哪样便宜用哪样。
        从输出往输入做，这样轮到一个单元的时候，它的负载已经定了。shrink：本来偏大的也往小里换。"""
        cells, nets, ports = self.m["cells"], self.nets(), self.port_xy()
        w = widths()
        level: dict[str, int] = {}
        users = {b: [i for i, q in v if q in C.INS[short(cells[i])]] for b, v in nets.items()}
        out_of = {i: [b[0] for q, b in c["connections"].items() if q in C.OUTS[short(c)] and b] for i, c in cells.items()}

        def depth(i: str) -> int:                              # 离触发器或输出还有几级；锁存环遇到了就截断
            stack = [(i, 0)]
            while stack:
                j, s = stack.pop()
                if s == 0:
                    if j in level:
                        continue
                    level[j] = -1
                    stack.append((j, 1))
                    if C.INFO[cells[j]["type"]]["kind"] == "comb":
                        stack += [(u, 0) for b in out_of[j] for u in users.get(b, []) if u not in level]
                else:
                    ks = [level[u] for b in out_of[j] for u in users.get(b, []) if C.INFO[cells[u]["type"]]["kind"] == "comb"] if C.INFO[cells[j]["type"]]["kind"] == "comb" else []
                    level[j] = 1 + max(ks, default=0)
            return level[i]
        for i in list(cells):
            depth(i)
        count = {"up": 0, "down": 0, "buf": 0, "bad": 0}
        before = self.area()
        for i in sorted(cells, key=lambda i: level[i]):
            c = cells[i]
            base = C.INFO[c["type"]]["base"]
            if i.startswith("ck_") or len(out_of[i]) != 1 or base not in FAMILY:
                continue
            q = next(q for q in C.OUTS[short(c)] if c["connections"].get(q))
            b = out_of[i][0]
            if i in self.fixed and b not in ports and all(j in self.fixed for j, _ in nets.get(b, [])):
                continue                                       # 整根线都在寄存器堆里面：阵列没有空地，缓冲器只能放到外头去，线反而更长
            after = [j for j, _ in nets.get(b, []) if j != i]
            if len(after) == 1 and OWN.match(after[0]) and b not in ports:
                self.weight = {**self.weight, b: 5.0}          # 已经有自己的缓冲器了，只是离得还远：让搜索把它拉近，不要一个接一个地串下去
                continue
            pins, wire = self.loading(b, nets, ports)
            wire = detour(wire)
            row = [c["type"]] if i in self.fixed else [k for k in FAMILY[base] if shrink or C.INFO[k]["area"] >= C.INFO[c["type"]]["area"]]
            best = None
            for k in row:
                if slew(k, q, pins + wire) <= lim and not heavy(k, q, pins + wire):
                    cand = (w[k], k, None)
                    best = min(best, cand, key=lambda x: x[0]) if best else cand
                for f in BUFS:
                    if slew(f, "X", pins + wire) <= lim and not heavy(f, "X", pins + wire) and slew(k, q, pin_cap(f, "A") + 3) <= lim:
                        cand = (w[k] + w[f], k, f)
                        best = min(best, cand, key=lambda x: x[0]) if best else cand
                        break
            if not best:
                best = (0, row[-1], BUFS[-1]) if slew(row[-1], q, pins + wire) > lim else (0, row[-1], None)
                count["bad"] += 1
            _, k, f = best
            if k != c["type"]:
                count["up" if w[k] > w[c["type"]] else "down"] += 1
                c["type"] = k
            if f:
                x = self.fresh()
                sinks = [(j, p) for j, p in nets[b] if j != i]
                xy = [self.pin(j, p) for j, p in sinks] + ports.get(b, [])
                gx, gy = sum(x for x, _ in xy) / len(xy), sum(y for _, y in xy) / len(xy)
                hx, hy = self.pin(i, q)
                n = f"{tag}{count['buf']}"
                self.add(n, f[len(HD):], (0.9 * hx + 0.1 * gx, 0.9 * hy + 0.1 * gy) if i in self.fixed else (0.7 * hx + 0.3 * gx, 0.7 * hy + 0.3 * gy), A=b, X=x)
                if i in self.fixed:                            # 前面那个门钉死了，又弱：缓冲器要贴着它。不加重的话，搜索会把缓冲器拖到负载那一头去
                    self.weight = {**getattr(self, "weight", {}), b: 5.0}
                for j, p in sinks:
                    cells[j]["connections"][p] = [x]
                for po in self.m["ports"].values():
                    if po["direction"] == "output":
                        po["bits"] = [x if y == b else y for y in po["bits"]]
                for q in self.macros.values():
                    q["connections"] = {k: [x if y == b else y for y in v] for k, v in q["connections"].items()}
                count["buf"] += 1
        count["in"] = self.inputs(lim, tag)
        return {**count, "area": round(self.area() - before)}

    def inputs(self, lim: float, tag: str) -> int:
        """输入引脚：外面只有一个 inv_2 在推。带得太重的，在引脚旁边放一个缓冲器。触发器的时钟 clk 归时钟树管，不碰。"""
        cells, nets, ports, n = self.m["cells"], self.nets(), self.port_xy(), 0
        for k, p in sorted(self.m["ports"].items()):
            if p["direction"] != "input" or k == "clk" or k in ("VPWR", "VGND"):
                continue
            for b in list(p["bits"]):
                if len(nets.get(b, [])) == 1 and OWN.match(nets[b][0][0]):
                    self.weight = {**self.weight, b: 5.0}
                    continue
                pins, wire = self.loading(b, nets, ports)
                load = pins + detour(wire)
                if slew(HD + "inv_2", "Y", load) <= lim and not heavy(HD + "inv_2", "Y", load):
                    continue
                row = [HD + x for x in ("clkbuf_2", "clkbuf_4", "clkbuf_8", "clkbuf_16")] if "clk" in k else BUFS
                f = next((f for f in row if slew(f, "X", load) <= lim and not heavy(f, "X", load)), row[-1])
                x = self.fresh()
                sinks = list(nets.get(b, []))
                here = ports.get(b) or [self.pin(*sinks[0])]
                self.add(f"{tag}i{n}", f[len(HD):], here[0], A=b, X=x)
                for i, q in sinks:
                    cells[i]["connections"][q] = [x]
                for q in self.macros.values():
                    q["connections"] = {a: [x if y == b else y for y in v] for a, v in q["connections"].items()}
                n += 1
        return n

    HOLD = [(0.052, ("buf_1",)), (0.105, ("buf_1", "buf_1")), (0.135, ("dlygate4sd1_1",)), (0.34, ("dlygate4sd3_1",)), (9, ("dlygate4sd3_1", "dlygate4sd3_1"))]      # ff 下能拖多少 ns（打了 5% 的折），占 3、6、7、8 格

    def fix_hold(self, name: str, margin: float = 0.03, **k) -> dict:
        """自己修 hold：差多少补多少。工具不论差 0.02 还是 0.2，补的都是同一种 8 格的延迟单元；差得少的，一个 3 格的缓冲器就够。"""
        case = self.case(name, upto="repair", repair=[], dont_touch=sorted(self.fixed), **k)
        case["ask"] = [f'foreach c {{tt ss ff}} {{ foreach p [find_timing_paths -path_delay min -corner $c -group_path_count 5000 -endpoint_path_count 1 -slack_max {margin}] {{ puts "H $c [get_full_name [get_property $p endpoint]] [get_property $p slack]" }} }}']
        r = F.place(case)
        if "error" in r:
            raise RuntimeError(r["error"])
        need: dict[str, float] = {}
        for c, pin, s in re.findall(r"^H (\S+) (\S+) (\S+)$", (F.folder(case) / "place.log").read_text(encoding="utf-8"), re.M):
            scale = {"tt": 1.55, "ss": 3.2, "ff": 1.0}[c]                       # 同一个单元在慢的角上拖得更久
            need[pin] = max(need.get(pin, 0), (margin - float(s)) / scale)
        put: dict[str, int] = {}
        self.turn = getattr(self, "turn", 0) + 1               # 第几遍：名字里带上，两遍补在同一个地方也不会重名
        late: dict[int, float] = {}                            # 阵列里的写数据抢在脉冲关掉以前变：整根数据线一起拖，不是一只脚一只脚地拖
        for pin, d in need.items():
            i, _, q = pin.replace("\\", "").rpartition("/")
            if i in self.fixed:
                b = self.m["cells"][i]["connections"][q][0]
                late[b] = max(late.get(b, 0), d)
        for b, d in late.items():
            put["写数据"] = put.get("写数据", 0) + 1
            v = [(i, q) for i, q in self.nets()[b] if i in self.fixed]
            xy, net = [self.pin(i, q) for i, q in v], b
            for n, kind in enumerate(next(v for lim, v in self.HOLD if d <= lim)):
                out = self.fresh()
                self.add(f"late{self.turn}_{b}_{n}", kind, (sum(x for x, _ in xy) / len(xy), min(y for _, y in xy) - 3), A=net, X=out)
                net = out
            f = self.fresh()                                   # 延迟单元推不动一整列，后面再跟一个缓冲器
            self.add(f"late{self.turn}_{b}_z", "buf_4", (sum(x for x, _ in xy) / len(xy), min(y for _, y in xy) - 3), A=net, X=f)
            for i, q in v:
                self.m["cells"][i]["connections"][q] = [f]
        for pin, d in need.items():
            if "/" not in pin:
                continue                                       # 输出引脚
            i, q = pin.rsplit("/", 1)
            i = i.replace("\\", "")
            if i in self.macros or i in self.fixed:
                continue                                       # 宏的时钟错开半个周期，保持时间宽裕得很
            net = self.m["cells"][i]["connections"][q][0]
            x, y = self.pin(i, q)
            for n, kind in enumerate(next(v for lim, v in self.HOLD if d <= lim)):
                out = self.fresh()
                self.add(f"hold{self.turn}_{re.sub('[^A-Za-z0-9]+', '_', i).strip('_')}_{q}_{n}", kind, (x - 1.5, y - 1.2), A=net, X=out)
                net = out
                put[kind] = put.get(kind, 0) + 1
            self.m["cells"][i]["connections"][q] = [net]
        self.report = r
        return put

    def urgent(self, name: str, room: float = 2.5, most: float = 4.0, **k) -> int:
        """问每根线还剩多少 ns 的余量，不到 room 的，局部搜索时算得重一些，最急的算 most 倍。返回加重了几根。"""
        case = self.case(name, upto="repair", repair=[], dont_touch=sorted(self.fixed), **k)
        case["ask"] = ['foreach i [$block getInsts] { foreach it [$i getITerms] { if {[$it isOutputSignal]} { set n "[$i getName]/[[$it getMTerm] getName]"; puts "S $n [get_property [get_pins $n] slack_max]" } } }']
        r = F.place(case)
        if "error" in r:
            raise RuntimeError(r["error"])
        self.weight, n = {}, 0
        for pin, s in re.findall(r"^S (\S+) (-?[\d.]+)$", (F.folder(case) / "place.log").read_text(encoding="utf-8"), re.M):
            i, q = pin.rsplit("/", 1)
            b = self.m["cells"].get(i, {}).get("connections", {}).get(q)
            if b and float(s) < room:
                self.weight[b[0]] = 1 + (most - 1) * min(1.0, (room - float(s)) / room)
                n += 1
        self.report = r
        return n

    # ── 看网表 ──
    def nets(self) -> dict[int, list]:
        out: dict[int, list] = {}
        for i, c in self.m["cells"].items():
            for q, b in c["connections"].items():
                if b and isinstance(b[0], int):
                    out.setdefault(b[0], []).append((i, q))
        return out

    def drivers(self) -> dict[int, tuple]:
        return {b: (i, q) for b, v in self.nets().items() for i, q in v if q in C.OUTS[short(self.m["cells"][i])]}

    def pin(self, i: str, q: str) -> tuple[float, float]:
        r, s, mir = self.at[i]
        c = self.m["cells"][i]
        dx, dy = lef_pins()[c["type"]][q]
        return s * SITE + (widths()[c["type"]] * SITE - dx if mir else dx), r * ROW + (ROW - dy if r % 2 else dy)

    def macro_bits(self) -> list[tuple]:
        """（线, 宏, 脚的名字）。"""
        return [(b, i, pnr.bit(q, j, len(v))) for i, c in self.macros.items() for q, v in c["connections"].items() for j, b in enumerate(v) if isinstance(b, int)]

    def port_xy(self) -> dict[int, list]:
        """接着芯片引脚、接着宏的线：脚在哪里，µm，从核心区左下角算。"""
        out: dict[int, list] = {}
        for b, i, q in self.macro_bits():
            out.setdefault(b, []).append(self.macro_xy[i, q])
        for k, p in self.m["ports"].items():
            for j, b in enumerate(p["bits"]):
                n = pnr.bit(k, j, len(p["bits"]))
                if isinstance(b, int) and n in self.pins:
                    x, y, *_ = self.pins[n]
                    out.setdefault(b, []).append((x - MX * SITE, y - MY * ROW))
        return out

    def wire(self) -> float:
        """全部网络的半周长之和，µm。"""
        ports, total = self.port_xy(), 0.0
        for b, v in self.nets().items():
            xy = [self.pin(i, q) for i, q in v] + ports.get(b, [])
            total += max(x for x, _ in xy) - min(x for x, _ in xy) + max(y for _, y in xy) - min(y for _, y in xy)
        return total

    def filling(self) -> float:
        return sum(widths()[c["type"]] for c in self.m["cells"].values()) / (self.rows * self.sites - sum(b - a for _, a, b in self.blocked))

    def area(self) -> float:
        return sum(widths()[c["type"]] for c in self.m["cells"].values()) * SITE * ROW

    # ── 局部搜索 ──
    def refine(self, moves: int = 30_000_000, t0: float = 4.0, t1: float = 0.05, seed: int = 1, window: float = 60.0, only: set | None = None, pins: float | None = None, cap: float | None = None) -> tuple:
        """返回（搜索以前、以后的线长，µm）。only：只许动这些。pins：引脚太挤的罚款（µm），cap：每 10 格几个引脚以内不罚。"""
        pins, cap = self.crowd[0] if pins is None else pins, self.crowd[1] if cap is None else cap
        w, cells = widths(), self.m["cells"]
        move = [i for i in cells if i not in self.fixed and (only is None or i in only)]
        moving = set(move)
        still = [i for i in cells if i not in moving]
        ports = self.port_xy()
        for i in still:                                        # 不动的单元：占地方，它的脚当成固定的引脚
            for q, b in cells[i]["connections"].items():
                if b and isinstance(b[0], int):
                    ports.setdefault(b[0], []).append(self.pin(i, q))
        nets: dict[int, int] = {}
        body = []
        pad = {i: self.pad.get(short(cells[i]), 0) for i in move}
        for i in move:
            c = cells[i]
            r, s, mir = self.at[i]
            s, e = s - pad[i], pad[i] * SITE                   # 空的格子算在单元里，摆完再退回来
            ps = [(nets.setdefault(b[0], len(nets)), lef_pins()[c["type"]][q][0] + e, lef_pins()[c["type"]][q][1]) for q, b in c["connections"].items() if b and isinstance(b[0], int) and q in lef_pins()[c["type"]]]
            body.append(f"{w[c['type']] + 2 * pad[i]} {r} {s} {mir} {len(ps)} " + " ".join(f"{a} {x:.3f} {y:.3f}" for a, x, y in ps))
        block = self.blocked + [(self.at[i][0], self.at[i][1], self.at[i][1] + w[cells[i]["type"]]) for i in still]
        t = [f"{self.rows} {self.sites} {len(move)} {len(nets)} {len(block)} {moves} {t0} {t1} {seed} {window} {pins} {cap}"] + [f"{r} {a} {b}" for r, a, b in block] + body
        for b in nets:
            p = ports.get(b)
            t.append(f"{self.weight.get(b, 1.0):.3f} {int(bool(p))}" + (f" {min(x for x, _ in p):.3f} {max(x for x, _ in p):.3f} {min(y for _, y in p):.3f} {max(y for _, y in p):.3f}" if p else ""))
        r = subprocess.run([binary()], input="\n".join(t), capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(f"摆不下：{r.stderr}")
        for i, x in zip(move, r.stdout.split("\n")):
            a, b, f = x.split()
            self.at[i] = (int(a), int(b) + pad[i], int(f))
        first, last, check, _, _, *self.crowded = map(float, r.stderr.split())                 # 最后两个：超出的引脚一共几个、最挤的一小块有几个
        assert abs(last - check) < 1, "搜索里记的账和重新算的对不上"
        return first, last

    # ── 改网表 ──
    def fresh(self) -> int:
        self._wire = max([getattr(self, "_wire", 0)] + [b[0] for c in self.m["cells"].values() for b in c["connections"].values() if b and isinstance(b[0], int)] + [b for p in self.m["ports"].values() for b in p["bits"] if isinstance(b, int)] + [b for b, *_ in self.macro_bits()]) + 1
        return self._wire

    def add(self, name: str, kind: str, at: tuple, **pins) -> None:
        """at：(x, y)，µm：想放的地方。"""
        if name in self.m["cells"]:                            # 第二遍补 hold 的时候真的重过名：前一个延迟单元被盖掉，电路就变了，等价性检查才发现
            raise ValueError(f"已经有一个叫 {name} 的单元")
        self.m["cells"][name] = {"type": HD + kind, "connections": {p: [b] for p, b in pins.items()}}
        self.at[name] = (min(self.rows - 1, max(0, round(at[1] / ROW))), min(self.sites - 1, max(0, round(at[0] / SITE))), 0)

    def clock_tree(self, clock: str = "clk", leaf: float = 75.0, mids: int = 2, icg: str = "dlclkp_4", plain: str = "clkbuf_4", mid: str = "clkbuf_8", root: str = "", tune: dict | None = None) -> dict:
        """拆掉网表里原有的门控单元和时钟缓冲器，照触发器的位置重新长一棵。

        leaf：一组最多带多少 fF（触发器的时钟脚加上估计的线）；同一个使能的触发器才能分在一组，每组一个门控单元。
        没有使能的那些用普通缓冲器带。mids：中间那一级几个。
        tune：{组名的一部分: (ff 下想要的延迟 ns, 最多带多少 fF)}：每一组从三种大小里挑延迟最接近的那一个，用来安排时钟到达的先后。"""
        cells = self.m["cells"]
        ck = self.m["ports"][clock]["bits"][0]
        nets = self.nets()
        sinks: dict = {}                                       # 使能（没有就是 None）→ [(实例, 时钟脚)]
        gone = []

        def walk(b: int, en) -> None:
            for i, q in nets.get(b, []):
                s = short(cells[i])
                if s.startswith("dlclkp") and q == "CLK":
                    gone.append(i)
                    e = cells[i]["connections"]["GATE"][0]
                    if en is not None and e != en:
                        raise ValueError(f"{i}：门控单元串着门控单元，这里不会处理")
                    walk(cells[i]["connections"]["GCLK"][0], e)
                elif s.startswith(("clkbuf", "buf", "clkinvlp")) and q == "A":
                    gone.append(i)
                    walk(cells[i]["connections"]["X"][0], en)
                elif q in C.INS[s]:
                    sinks.setdefault(en, []).append((i, q))
        walk(ck, None)
        gates = [x for x in sinks.get(None, []) if C.INFO[cells[x[0]]["type"]]["kind"] != "ff"]      # 锁存器的写脉冲：直接挂在中间那一级
        sinks[None] = [x for x in sinks.get(None, []) if x not in gates]
        for i in gone:
            del cells[i]
            self.at.pop(i, None)

        def split(v: list, leaf: float) -> list[list]:
            """对半切，直到每一份都带得动：沿长的那一边切，个数取平。"""
            xy = [self.pin(i, q) for i, q in v]
            sx, sy = max(x for x, _ in xy) - min(x for x, _ in xy), max(y for _, y in xy) - min(y for _, y in xy)
            load = sum(pin_cap(cells[i]["type"], q) for i, q in v) + CAP * (sx + sy) * max(1.0, 0.5 + 0.09 * len(v) ** 0.9)
            if load <= leaf or len(v) < 2:
                return [v]
            v = sorted(v, key=lambda t: self.pin(*t)[0 if sx > sy else 1])
            n = math.ceil(load / leaf)
            k = len(v) * (n // 2) // n if n > 1 else len(v) // 2
            k = min(max(1, k), len(v) - 1)
            return split(v[:k], leaf) + split(v[k:], leaf)

        tops = list(gates)
        info = []
        for en, v in sinks.items():
            if not v:
                continue
            g = self.fresh()
            tag = re.sub(r"[^A-Za-z0-9]+", "_", min((n for n, q in self.m["netnames"].items() if en in q["bits"]), key=len, default=str(en))).strip("_") if en is not None else "free"
            kind, most = next((x for t, x in (tune or {}).items() if t in tag), (icg if en is not None else plain, leaf))
            for k, part in enumerate(split(v, most)):
                xy = [self.pin(i, q) for i, q in part]
                if isinstance(kind, float):
                    fF = sum(pin_cap(cells[i]["type"], q) for i, q in part) + CAP * (max(x for x, _ in xy) - min(x for x, _ in xy) + max(y for _, y in xy) - min(y for _, y in xy)) * max(1.0, 0.5 + 0.09 * len(part) ** 0.9)
                    row = ("dlclkp_1", "dlclkp_2", "dlclkp_4") if en is not None else ("clkbuf_2", "clkbuf_4", "clkbuf_8")
                    cell = min(row, key=lambda x: abs(lag(x, fF) - kind))
                else:
                    cell = kind
                at = (sorted(x for x, _ in xy)[len(xy) // 2], sorted(y for _, y in xy)[len(xy) // 2])
                g = self.fresh()
                name = f"ck_{tag}_{k}"
                self.add(name, cell, at, **({"CLK": ck, "GATE": en, "GCLK": g} if en is not None else {"A": ck, "X": g}))
                for i, q in part:
                    cells[i]["connections"][q] = [g]
                tops.append((name, "CLK" if en is not None else "A"))
                info.append((name, cell, len(part)))
        # 上面一级：叶子按位置分成 mids 份，各由一个缓冲器带；引脚直接推这几个
        src = ck
        if root:
            src = self.fresh()
            self.add("ck_root", root, (self.sites * SITE / 2, self.rows * ROW / 2), A=ck, X=src)
        parts = [tops]
        while len(parts) < mids:
            parts.sort(key=len, reverse=True)
            v = parts.pop(0)
            xy = [self.pin(*t) for t in v]
            d = 0 if max(x for x, _ in xy) - min(x for x, _ in xy) > max(y for _, y in xy) - min(y for _, y in xy) else 1
            v = sorted(v, key=lambda t: self.pin(*t)[d])
            parts += [v[:len(v) // 2], v[len(v) // 2:]]
        for k, v in enumerate(parts):
            xy = [self.pin(*t) for t in v]
            g = self.fresh()
            self.add(f"ck_mid_{k}", mid, (sum(x for x, _ in xy) / len(xy), sum(y for _, y in xy) / len(xy)), A=src, X=g)
            for i, q in v:
                cells[i]["connections"][q] = [g]
        return {"leaves": len(info), "removed": len(gone), "gates": len(gates), "info": info}

    def retune(self, tune: dict) -> dict:
        """单元都摆好以后，照现在真的负载，重新给每片叶子挑大小，让时钟到得和想要的一样晚。
        种树的时候挑过一次，可是那时触发器还散着；搜索把一组的触发器拉到一起，负载变小，叶子就都快了，排好的先后也就没有了。
        三种大小都嫌快，就在前面串一两个最小的时钟缓冲器。返回 {叶子: (想要, 做到)}，ns。"""
        cells, nets, done = self.m["cells"], self.nets(), {}
        for name in sorted(i for i in cells if i.startswith("ck_") and not i.startswith(("ck_mid", "ck_root")) and "_f" not in i.rsplit("_", 1)[-1]):
            c = cells[name]
            gated = "dlclkp" in c["type"]
            want = next((x[0] for t, x in tune.items() if t in name), None)
            if not isinstance(want, float):
                continue
            v = [(i, q) for i, q in nets[c["connections"]["GCLK" if gated else "X"][0]] if i != name]
            xy = [self.pin(i, q) for i, q in v]
            fF = sum(pin_cap(cells[i]["type"], q) for i, q in v) + CAP * (max(x for x, _ in xy) - min(x for x, _ in xy) + max(y for _, y in xy) - min(y for _, y in xy)) * max(1.0, 0.5 + 0.09 * len(v) ** 0.9)
            pin = "CLK" if gated else "A"
            best = None
            for kind in ("dlclkp_1", "dlclkp_2", "dlclkp_4") if gated else ("clkbuf_2", "clkbuf_4", "clkbuf_8"):
                for n in range(3):
                    d = lag(kind, fF) + n * lag("clkbuf_1", pin_cap(HD + kind, pin) + 1.5)
                    best = min(best or (9,), (abs(d - want) + 0.004 * n, d, kind, n))
            _, d, kind, n = best
            c["type"] = HD + kind
            x, y = self.pin(name, pin)
            for k in range(n):
                g = self.fresh()
                self.add(f"{name}_f{k}", "clkbuf_1", (x - 1.5, y - 1.2), A=c["connections"][pin][0], X=g)
                c["connections"][pin] = [g]
            done[name] = (want, round(d, 3), n)
        return done

    # ── 交给 flow.py ──
    def case(self, name: str, **more) -> dict:
        path = HERE / "build" / "nets" / f"{name}.v"
        path.parent.mkdir(parents=True, exist_ok=True)
        names = {k: {"bits": p["bits"], "hide_name": 0} for k, p in self.m["ports"].items()}        # 输出引脚前面插了缓冲器，引脚就换了一根线；旧线还叫引脚的名字，写出去两根会并成一根
        C.write({**self.m, "netnames": {**self.m["netnames"], **names}, "cells": {**self.m["cells"], **self.macros}}, path)
        return {**self.args, "name": name, "net": str(path), "coords": {i: (s, r, ORIENT[(r % 2, f)]) for i, (r, s, f) in self.at.items()}, "pins": self.pins, "cts": "own", "ports": False, **({"own_taps": self.taps} if self.taps else {}), **more}

    def copy(self) -> "Chip":
        return copy.deepcopy(self)

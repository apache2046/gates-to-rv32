"""第 sta 章的生成器：手算的那条路、处理器最慢的路、各种改法的对照、几种综合设置、三个工艺角、借时间的时间图。数字全部来自 asic/sta。"""
import json
import re

from figlib import Fig
import markup
from genlib import code, gen, run, table

STA = "asic/sta"
DEPS = ["tools/asic.py", "cpu/common/*.sv", "cpu/trap/*.sv", "cpu/tb/synth_top.sv"]


def sta(top: str, period: float = 3, **knobs) -> dict:
    flags = "".join(f" {k}={v}" for k, v in knobs.items())
    return json.loads(run(f'make -s sta TOP={top} PERIOD={period:g}{flags} FLAGS=--json', STA, deps=DEPS).out)


def need_ns(d: dict) -> float:
    """最短的时钟周期 = 现在的周期 − 最差的 slack"""
    return d["period"] - d["wns"]


def check(ok: bool, what: str) -> None:
    if not ok:
        raise RuntimeError(f"和正文的说法对不上：{what}")


@gen("sta_hand")
def sta_hand(pg, pos, kw, cap):
    """three.v 的电路图，每一级标上手算的延迟，下面是同一条路的时间轴。"""
    d = json.loads(run("make -s hand H=--json", STA).out)
    s, T = d["setup"], 1000 * d["period"]
    rows = s["rows"]
    ps = lambda v: f"{1000 * v:.1f}"
    f = Fig(860, 372)
    u1 = f.gate("nand", 214, 42, s=1.05)
    a, b, c = (f.reg(24, y, 50, 40, n, role="seq", size=13, mono=True) for y, n in ((u1["a"][1] - 20, "ff_a"), (92, "ff_b"), (158, "ff_c")))
    u2 = f.gate("nor", 372, 92, s=1.05)
    u3 = f.gate("xor", 542, 100, s=1.05)
    y = f.reg(766, 100, 50, 40, "ff_y", role="seq", size=13, mono=True)
    x = f.reg(372, 26, 50, 40, "ff_x", role="io", size=13, mono=True)
    f.wire(a.r, "h", u1["a"][0], role="comb") if abs(a.cy - u1["a"][1]) < 1 else f.wire(a.r, "h", 180, "v", u1["a"][1], "h", u1["a"][0], role="comb")
    f.wire(b.r, "h", 150, "v", u1["b"][1], "h", u1["b"][0], role="hot", width=2.4)
    f.dot(150, b.cy, "hot")
    f.wire((150, b.cy), "v", 216, "h", 500, "v", u3["b"][1], "h", u3["b"][0], role="comb")
    f.wire(c.r, "h", 330, "v", u2["b"][1], "h", u2["b"][0], role="comb")
    f.wire(u1["o"], "h", 312, "v", u2["a"][1], "h", u2["a"][0], role="hot", width=2.4)
    f.dot(312, u1["o"][1], "comb")
    f.wire((312, u1["o"][1]), "v", x.cy, "h", x.x, role="comb")
    f.wire(u2["o"], "h", 470, "v", u3["a"][1], "h", u3["a"][0], role="hot", width=2.4)
    f.wire(u3["o"], "h", y.x, role="hot", width=2.4)
    for gx, gy, name, k in ((112, 84, "", 0), (236, 104, "u1 与非", 1), (396, 154, "u2 或非", 2), (572, 164, "u3 异或", 3)):
        if name:
            f.text(gx, gy, name, 12, "f-ink2")
        f.pill(gx, gy + (18 if name else 0), f"{'↑' if rows[k]['edge'] == 'rise' else '↓'} {ps(rows[k]['delay'])}", "hot", 12, mono=True)
    # 时间轴
    x0, x1, yb = 60, 820, 262
    X = lambda t: x0 + (x1 - x0) * t / T
    f.line(x0, yb + 46, x1, yb + 46, role="io", width=1.2)
    for t in range(0, int(T) + 1, 250):
        f.line(X(t), yb + 46, X(t), yb + 51, role="io", width=1.2)
        f.text(X(t), yb + 63, str(t), 11.5, "f-ink2", mono=True)
    f.text(x1, yb + 82, "ps", 11.5, "f-ink2", anchor="end")
    at = 0.0
    for r, role in zip(rows, ("seq", "comb", "ctl", "data")):
        w = X(1000 * r["at"]) - X(at)
        f.rect(X(at), yb, max(w - 1.5, 1), 26, f"f-{role}", 3)
        if w > 20:
            f.text(X(at) + w / 2, yb + 13, r["inst"], 11.5, f"t-{role}", mono=True, weight=650)
        at = 1000 * r["at"]
    need = 1000 * s["required"]
    f.rect(X(need), yb, X(T) - X(need), 26, "f-io", 3)
    f.text(X(need) - 5, yb + 1, f"建立时间 {ps(s['margin'])}", 12, "f-ink2", anchor="end")
    f.brace(X(at), X(need), yb + 32, "", up=False, role="mem")
    f.text((X(at) + X(need)) / 2, yb + 12, f"slack = {need:,.1f} − {at:,.1f} = {1000 * s['slack']:,.1f} ps", 13.5, "t-mem", weight=700)
    f.text(X(at) + 4, yb - 11, f"到达 {at:.1f}", 12.5, "t-hot", weight=700, anchor="middle")
    f.line(X(0), yb - 24, X(0), yb + 46, role="seq", width=1.6, dash=True)
    f.line(X(T), yb - 24, X(T), yb + 46, role="seq", width=1.6, dash=True)
    f.text(X(0), yb - 33, "发射沿", 12, "t-seq", weight=650)
    f.text(X(T), yb - 33, "捕获沿", 12, "t-seq", weight=650)
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=kw.get("id"), src="make hand，sky130 典型角")


# ───────────────────────── 处理器最慢的那条路 ─────────────────────────
DATA = ("mem_wb.wb_data", "ex_mem.result", "id_ex.rs1_data", "id_ex.rs2_data", "id_ex.imm", "id_ex.pc", "a_base", "b_base")
PHASE = {"ff": ("时钟到输出", "seq"), "sel": ("操作数从哪里取", "ctl"), "op": ("选出操作数", "data"), "sum": ("32 位的加减、比较", "comb"), "jump": ("跳不跳，和后面的选择", "hot"),
         "su": ("建立时间", "io")}


def phases(w: dict) -> list[tuple[str, float]]:
    """照着“已经和哪些寄存器有关”把一条路分段：[(段, ps), …]"""
    out, seen = [], set()
    for k, s in enumerate(w["stages"][:-1]):
        sup = s.get("support", {})
        seen |= set(sup)
        bits = max((sup.get(f, 0) for f in DATA), default=0)
        kind = "ff" if k == 0 else "jump" if seen & {"id_ex.funct3", "id_ex.ctrl.branch", "id_ex.ctrl.jump"} else "sum" if bits > 1 else "op" if bits else "sel"
        if out and out[-1][0] == kind:
            out[-1][1] += s["step"]
        else:
            out.append([kind, s["step"]])
    return [(k, v) for k, v in out]


@gen("sta_path")
def sta_path(pg, pos, kw, cap):
    """几个版本最慢的路，按同一个时间比例画，按“在做什么”上色。"""
    T, runs = 3, [("原样", "core_trap"), ("forwarding 的选择提前算", "core_early"), ("操作数也先选一半", "core_flat")][:int(kw.get("n", 3))]
    data = [(name, sta(top, T, DETAIL=1)) for name, top in runs]
    f = Fig(860, 30 + 78 * len(data))
    x0, x1, end = 24, 836, 3.4
    X = lambda ns: x0 + (x1 - x0) * ns / end
    used = []
    for i, (name, d) in enumerate(data):
        w, y = d["max"][0], 66 + 78 * i
        f.text(x0, y - 12, f"{name}：{w['from']} → {w['to']}，{w['levels']} 级", 12.5, "f-ink", anchor="start", weight=650)
        at = 0.0
        for kind, ps in phases(w) + [("su", 1000 * (T - w["required"]))]:
            f.rect(X(at), y, max(X(at + ps / 1000) - X(at) - 1.5, 1), 26, f"f-{PHASE[kind][1]}", 3)
            if X(at + ps / 1000) - X(at) > 40:
                f.text((X(at) + X(at + ps / 1000)) / 2, y + 13, f"{ps:.0f}", 11.5, f"t-{PHASE[kind][1]}", mono=True, weight=650)
            at += ps / 1000
            if kind not in used:
                used.append(kind)
        f.text(X(at) + 6, y + 13, f"{at:.2f} ns", 12.5, "t-mem" if at <= T else "t-hot", anchor="start", weight=750)
    f.line(X(T), 44, X(T), 66 + 78 * len(data) - 42, role="seq", width=1.6, dash=True)
    f.text(X(T), 34, "3 ns", 12, "t-seq", weight=700)
    lx = x0
    for kind in [k for k in PHASE if k in used]:
        f.rect(lx, 8, 13, 13, f"f-{PHASE[kind][1]}", 3)
        f.text(lx + 19, 15, PHASE[kind][0], 12, "f-ink2", anchor="start")
        lx += 34 + sum(12.4 if ord(ch) > 0x2E80 else 7 for ch in PHASE[kind][0])
    first = phases(data[0][1]["max"][0])
    check([k for k, _ in first] == ["ff", "sel", "op", "sum", "jump"] and data[0][1]["max"][0]["from"].startswith("mem_wb.rd["), f"core_trap 的五段：{first}")
    if len(data) == 3:
        e, g = (d["max"][0] for _, d in data[1:])
        check(e["from"] == "fwd1_wb" and e["to"].startswith("ex_mem.tval") and g["from"].startswith("b_fwd") and g["to"] == "pc[0]", f"{e['from']} → {e['to']}，{g['from']} → {g['to']}")
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=kw.get("id"), src="make sta DETAIL=1，sky130 典型角，单位 ps")


@gen("sta_fixes")
def sta_fixes(pg, pos, kw, cap):
    """不改 RTL 的两招、改 RTL 的两招，各换来多少。"""
    rows, need, area = [], {}, {}
    for key, name, top, knobs in (("area", "图省面积的配方", "core_trap", {"RECIPE": "area"}), ("area_ks", "　加上 Kogge-Stone 进位树", "core_trap", {"RECIPE": "area", "ADDER": "ks"}),
                                  ("speed", "图快的配方", "core_trap", {}), ("speed_ks", "　加上 Kogge-Stone 进位树", "core_trap", {"ADDER": "ks"}),
                                  ("early", "再把 forwarding 的选择提前算", "core_early", {}), ("flat", "再把操作数先选一半", "core_flat", {})):
        d = sta(top, 3, **knobs)
        w, need[key], area[key] = d["max"][0], need_ns(d), d["area"]
        rows.append([name, f"{need[key]:.2f} ns", f"{1000 / need[key]:.0f} MHz", f"{code(w['from'])} → {code(w['to'])}", str(w["levels"]), f"{d['area']:,.0f}"])
    check(need["speed"] < 0.45 * need["area"] and 0.35 < need["speed"] - need["early"] < 0.6 and 0 < need["early"] - need["flat"] < 0.2 and need["area_ks"] < need["area"] - 0.3
          and 0 < need["speed"] - need["speed_ks"] < 0.1 and area["early"] < area["speed"] < area["flat"], f"{need} {area}")
    return table(["", "最短的周期", "频率", "最慢的路", "级数", "面积 µm²"], rows, ".rr.rr")


@gen("sta_sweep")
def sta_sweep(pg, pos, kw, cap):
    """换几种综合设置，收益还在不在。"""
    tops, targets, trees = ("core_trap", "core_early", "core_flat"), (1000, 3000, 4000), (("默认", {}), ("Kogge-Stone", {"ADDER": "ks"}))
    rows, gain = [], {"early": [], "flat": []}
    for name, knobs in trees:
        for t in targets:
            n = [need_ns(sta(top, 3, **knobs, **({} if t == 1000 else {"TARGET": t}))) for top in tops]
            gain["early"].append(n[0] - n[1])
            gain["flat"].append(n[1] - n[2])
            rows.append([name, f"{t:,}", *(f"{v:.2f}" for v in n), *(f"{x:+.2f}".replace("-", "−") if abs(x) >= 0.005 else "0.00" for x in (n[0] - n[1], n[1] - n[2]))])
    check(min(gain["early"]) > 0.1 and min(gain["flat"]) < 0 < 0.1 < max(gain["flat"]) < 0.2, f"{gain}")
    return table(["进位树", "目标延迟 ps", "原样 ns", "选择提前算", "操作数先选", "第一处改动省下", "第二处再省"], rows, ".rrrrrr")


@gen("sta_corners")
def sta_corners(pg, pos, kw, cap):
    """同一份网表放到三个工艺角：建立时间看最短周期，保持时间看最差的 slack。"""
    names, rows, got = {"ss": "慢 ss，1.60 V，100 °C", "tt": "典型 tt，1.80 V，25 °C", "ff": "快 ff，1.95 V，−40 °C"}, [], {}
    for c, what in names.items():
        d = [sta(top, 3, **({} if c == "tt" else {"CORNER": c})) for top in ("core_trap", "core_early")]
        got[c] = [need_ns(x) for x in d] + [min(x["hold_wns"] for x in d)]
        rows.append([what, *(f"{need_ns(x):.2f} ns，{1000 / need_ns(x):.0f} MHz" for x in d), f"{got[c][2]:.2f} ns"])
    check(got["ss"][0] > 1.8 * got["tt"][0] > 2.5 * got["ff"][0] and got["ff"][2] < got["tt"][2] < got["ss"][2] and got["ff"][2] > 0, f"{got}")
    return table(["工艺角", "原样：最短的周期", "选择提前算：最短的周期", "保持时间最差的 slack"], rows, ".rrr")


# ───────────────────────── 挪寄存器，借时间 ─────────────────────────
@gen("sta_borrow")
def sta_borrow(pg, pos, kw, cap):
    """三种摆法画在同一条时间轴上，两个周期。"""
    T = 2.2
    d = {k: v[0]["ends"] for k, v in json.loads(run(f'make -s borrow T="--json {T}"', STA, deps=["tools/asic.py"]).out).items()}
    ff, rt, la = d["pipe_ff"], d["pipe_rt"], d["pipe_latch"]
    check(T < ff["t_q"]["arrival"] < 1.2 * T and rt["m_q"]["arrival"] < T and T / 2 < la["m_l"]["arrival"] < T < la["t_h"]["arrival"] < 1.5 * T, f"{d}")
    f = Fig(860, 344)
    x0, x1 = 128, 836
    X = lambda t: x0 + (x1 - x0) * t / (2 * T)
    f.raw(f'<path d="M{X(0)},48 V28 H{X(T / 2)} V48 H{X(T)} V28 H{X(1.5 * T)} V48 H{X(2 * T)} V28" class="f-wire s-seq" style="stroke-width:2"/>')
    f.text(x0 - 12, 38, "clk", 13, "t-seq", mono=True, weight=700, anchor="end")
    for t in (0, T, 2 * T):
        f.line(X(t), 22, X(t), 300, role="seq", width=1.2, dash=True)

    def bar(y, a, b, role, s=""):
        f.rect(X(a), y, max(X(b) - X(a) - 1.5, 1), 28, f"f-{role}", 4)
        if s:
            f.text((X(a) + X(b)) / 2, y + 14, s, 12, f"t-{role}", weight=650)

    def name(y, n, sub):
        f.text(x0 - 12, y + 6, n, 12.5, "f-ink", mono=True, weight=700, anchor="end")
        f.text(x0 - 12, y + 22, sub, 11.5, "f-ink2", anchor="end")
    y, late = 72, ff["t_q"]["arrival"]
    name(y, "pipe_ff", "触发器")
    bar(y, 0, T, "comb", "比较、挑选、加")
    bar(y, T, late, "hot")
    f.text(X(late) + 8, y + 9, f"{late:.2f} ns 才到，错过了 {T} ns 的沿", 12, "t-hot", anchor="start", weight=650)
    f.text(X(late) + 8, y + 24, f"后一段只要 {ff['y']['arrival']:.2f} ns", 11.5, "f-ink2", anchor="start")
    y = 136
    name(y, "pipe_rt", "寄存器往前挪")
    bar(y, 0, rt["m_q"]["arrival"], "comb", "比较、挑选")
    bar(y, T, T + rt["y"]["arrival"], "comb", "加、异或")
    y = 228
    name(y, "pipe_latch", "两排锁存器")
    for a, b, s in ((T / 2, T, "m_l 开着"), (T, 1.5 * T, "t_h 开着")):
        f.rect(X(a), y - 26, X(b) - X(a), 66, "f-mem", 0, 'opacity=".5"')
        f.text((X(a) + X(b)) / 2, y - 14, s, 12, "t-mem", weight=650)
    m, t = la["m_l"]["arrival"], la["t_h"]["arrival"]
    bar(y, 0, m, "comb", "比较、挑选")
    bar(y, m, t, "data", "加")
    bar(y, t, T + la["y"]["arrival"], "ctl")
    f.text(X(T + la["y"]["arrival"]) + 8, y + 14, "异或", 12, "t-ctl", anchor="start", weight=650)
    f.brace(X(T), X(t), y + 44, f"借 {t - T:.2f} ns", up=False, role="hot", size=12)
    f.brace(X(T / 2), X(m), y + 44, f"借 {m - T / 2:.2f} ns", up=False, role="hot", size=12)
    for k in range(5):
        f.text(X(k * T / 2), 322, f"{k * T / 2:.1f}", 11.5, "f-ink2", mono=True)
    f.text(x0 - 26, 322, "ns", 11.5, "f-ink2", anchor="end")
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=kw.get("id"), src="make borrow，OpenSTA，sky130 典型角")


@gen("sta_borrowcmp")
def sta_borrowcmp(pg, pos, kw, cap):
    """同一段逻辑，三种摆法，三个周期。"""
    periods, names = (2.6, 2.2, 1.8), {"pipe_ff": "触发器，放在加法之后", "pipe_rt": "触发器，挪到加法之前", "pipe_latch": "两排锁存器"}
    d = json.loads(run(f'make -s borrow T="--json {" ".join(map(str, periods))}"', STA, deps=["tools/asic.py"]).out)
    rows = []
    for top, what in names.items():
        cells = []
        for r in d[top]:
            b = max(r["ends"].values(), key=lambda e: e["borrow"])
            good = r["slack"] >= 0
            text = f"还剩 {r['slack']:.2f}" if good and top != "pipe_latch" else f"借 {b['borrow']:.2f}，最多 {b['limit']:.2f}" if good else f"差 {-r['slack']:.2f}"
            cells.append(f'<b style="color:var(--{"mem" if good else "hot"})">{"✓" if good else "✗"}</b> {text}')
        rows.append([code(top), what, *cells, f"{d[top][0]['area']:,.0f}"])
    ok = {t: [r["slack"] >= 0 for r in d[t]] for t in names}
    check(ok == {"pipe_ff": [True, False, False], "pipe_rt": [True, True, True], "pipe_latch": [True, True, False]}, str(ok))
    return table(["", "中间那一级", *(f"周期 {t} ns" for t in periods), "面积 µm²"], rows, ".....r")

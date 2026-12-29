#!/usr/bin/env python3
"""批改练习：python3 -B judge.py 练习名 文件。通过时最后一行是 PASS，退出码 0。"""
from __future__ import annotations

import csv
import importlib.util
import random
import re
import sys
from pathlib import Path

import draw
import mini
import recog
from kit import CELL_LEF, DATA, DRC, EXTRACT, HERE, RCX, TLEF, TRACKS
from plane import planes
from readtech import lef_layers, magic, rcx
from wire import farads, ohms


class Wrong(Exception):
    """答案不对，附上原因。"""


def answers(path: Path) -> dict[str, list[str]]:
    """每行“名字 = 答案 …”。"""
    out = {}
    for t in path.read_text(encoding="utf-8").splitlines():
        t = t.split("#")[0]
        if "=" in t:
            k, v = t.split("=", 1)
            out[k.strip()] = v.replace(",", " ").split()
    return out


def module(path: Path):
    spec = importlib.util.spec_from_file_location("answer", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ───────────────────────── where ─────────────────────────
def where(path: Path) -> None:
    q, names = lef_layers(), {Path(p).name for p in (TLEF, TRACKS, EXTRACT, DRC, RCX, CELL_LEF)} | {"layers.csv", "manual_rules.csv"}
    layer = {(r["layer"], r["datatype"]): r["name"] for r in csv.DictReader(open(DATA / "layers.csv", encoding="utf-8"))}
    lef, ext, drc, tab = (Path(p).name for p in (TLEF, EXTRACT, DRC, RCX))
    want = {   # 名字: (对的数, 哪些文件里有)
        "via3_mA": (q["via3"]["DCCURRENTDENSITY"][0], {lef}),
        "met4_height": (magic()["height"]["met4"][0], {ext}),
        "met3_track": (q["met3"]["PITCH"][0], {Path(TRACKS).name, lef}),
        "met4_couple": (rcx("met4")[1][0][1], {tab}),
        "nwell_space": (1.27, {drc, "manual_rules.csv"}),
        "layer_97_44": (layer["97", "44"], {"layers.csv"}),
    }
    said, bad = answers(path), []
    for k, (value, files) in want.items():
        a = said.get(k, [])
        if len(a) < 2 or "?" in a:
            print(f"  {k:<13}还没有填")
            bad.append(k)
            continue
        try:
            right = a[0] == value if isinstance(value, str) else abs(float(a[0]) / value - 1) < 0.01
        except ValueError:
            right = False
        there = a[1] in files
        say = "对" if right and there else "数不对" if not right else f"没有 {a[1]} 这个文件" if a[1] not in names else f"数对了，可是 {a[1]} 里没有写它"
        print(f"  {k:<13}{a[0]:<9}{a[1]:<44}{say}")
        bad += [] if right and there else [k]
    if bad:
        raise Wrong("不对的是 " + " ".join(bad))


# ───────────────────────── pick ─────────────────────────
def pick(path: Path) -> None:
    fets = {r["device"]: {k: float(v) if k != "device" else v for k, v in r.items()} for r in csv.DictReader(open(DATA / "fets.csv"))}
    n, p = [[f for f in fets.values() if f["device"][0] == c] for c in "np"]
    need = {   # 名字: (要什么, 候选, 条件, 比什么)
        "speed": ("1.8 V 的 N 管，开的电流最大", n, lambda f: f["volt"] == 1.8, lambda f: -f["ion_uA_per_um"]),
        "sleep": ("1.8 V 的 P 管，关着时漏得最少", p, lambda f: f["volt"] == 1.8, lambda f: f["ioff_A_per_um"]),
        "pad5": ("接得住 5 V 的 N 管，关着时每 µm 漏不到 1 nA", n, lambda f: f["volt"] >= 5 and f["ioff_A_per_um"] < 1e-9, lambda f: f["ioff_A_per_um"]),
        "cell": ("1.8 V 的 N 管，关着时每 µm 漏不到 1 pA", n, lambda f: f["volt"] == 1.8 and f["ioff_A_per_um"] < 1e-12, lambda f: f["ioff_A_per_um"]),
        "start": ("接得住 5 V 的 N 管，栅极只有 0.3 V 就已经过了阈值", n, lambda f: f["volt"] >= 5 and f["vt"] < 0.3, lambda f: f["vt"]),
    }
    said, bad = answers(path), []
    for k, (zh, pool, ok, rank) in need.items():
        best = min(filter(ok, pool), key=rank)["device"]
        a = (said.get(k) or ["?"])[0].replace("sky130_fd_pr__", "")
        if a not in fets:
            print(f"  {k:<7}{'还没有填' if a == '?' else a + '：data/fets.csv 里没有这个名字'}")
            bad.append(k)
            continue
        f = fets[a]
        why = "对" if a == best else "类型不对" if f not in pool else "条件不满足" if not ok(f) else "有更合适的"
        print(f"  {k:<7}{a:<16}最高 {f['volt']:g} V，阈值 {f['vt']:.3f} V，开 {f['ion_uA_per_um']:.0f} µA/µm，关 {f['ioff_A_per_um']:.1e} A/µm   {why}（要的是{zh}）")
        bad += [] if a == best else [k]
    if bad:
        raise Wrong("不对的是 " + " ".join(bad))


# ───────────────────────── ohm ─────────────────────────
def elmore(route: list, rd: float, load: float) -> tuple[float, float]:
    """参考答案的算法另写一遍：先把整条路拆成很多小段，一段一段加，和公式核对。返回（总电阻, 延迟 ps）。"""
    order = ["met1", "met2", "met3", "met4", "met5"]
    via = {m: lef_layers()[v]["RESISTANCE"][0] for v, m in zip(("via", "via2", "via3", "via4"), order[1:])}
    bits = []                                                            # 从驱动往负载走：(电阻, 后面那一头的电容)
    last = None
    for m, length in route:
        if last and last != m:
            a, b = sorted((order.index(last), order.index(m)))
            bits.append((sum(via[order[k]] for k in range(a + 1, b + 1)), 0.0))
        n = 400
        bits += [(ohms(m, length) / n, farads(m, length) / n)] * n
        last = m
    t, after = 0.0, sum(c for _, c in bits) + load
    t += rd * after
    for r, c in bits:                                                    # 每一小段的电容放在它自己的后一半：误差是 1/n 量级
        t += r * (after - c / 2)
        after -= c
    return sum(r for r, _ in bits), 0.69 * t / 1000


def ohm(path: Path) -> None:
    f, rnd = module(path).route_delay, random.Random(7)
    order = ["met1", "met2", "met3", "met4", "met5"]
    routes = [([("met1", 100.0)], 1000.0, 5.0), ([("met1", 10.0), ("met3", 500.0), ("met1", 10.0)], 500.0, 5.0)]
    routes += [([(rnd.choice(order), float(rnd.randint(5, 900))) for _ in range(rnd.randint(1, 5))], float(rnd.randint(100, 3000)), float(rnd.randint(1, 60))) for _ in range(40)]
    for k, (route, rd, load) in enumerate(routes):
        want = elmore(route, rd, load)
        try:
            got = f(list(route), rd, load)
            r, t = (float(x) for x in got)
        except (TypeError, ValueError):
            raise Wrong(f"route_delay 要返回两个数：（总电阻 Ω，延迟 ps）；现在返回 {f(list(route), rd, load)!r}") from None
        if k < 2:
            print(f"  {' → '.join(f'{m} {n:g}' for m, n in route):<36}驱动 {rd:g} Ω，负载 {load:g} fF：你算 {r:.1f} Ω，{t:.2f} ps；应当 {want[0]:.1f} Ω，{want[1]:.2f} ps")
        if abs(r - want[0]) > 0.002 * want[0] + 1e-3:
            raise Wrong(f"电阻不对：{route}，你算 {r:.2f} Ω，应当 {want[0]:.2f} Ω。换层的时候要加过孔")
        if abs(t - want[1]) > 0.005 * want[1] + 1e-3:
            raise Wrong(f"延迟不对：{route}，驱动 {rd:g} Ω，负载 {load:g} fF，你算 {t:.3f} ps，应当 {want[1]:.3f} ps")
    print(f"  {len(routes)} 条路都对")


# ───────────────────────── fet ─────────────────────────
EXTRA = [("licon.11", lambda L, v: (L["licon"] - L["poly"]).grow(v) & L["diff"] & L["poly"], (0.055,), "接触孔离沟道 0.055"),
         ("licon.15", lambda L, v: (L["licon"] & L["poly"]).grow(v) - L["npc"], (0.10,), "多晶硅上的接触孔，npc 四面多出 0.1"),
         ("nsdm/psdm", lambda L: L["nsdm"] & L["psdm"] & (L["diff"] | L["tap"]), (), "同一块有源区上，两种注入不能重叠"),
         ("implant", lambda L: (L["diff"] | L["tap"]) - L["nsdm"] - L["psdm"], (), "每块有源区都要有一种注入")]


def fet(path: Path) -> None:
    rects, names = draw.load(path)
    found = mini.check(rects, mini.RULES + EXTRA)
    for name, zh, (x0, y0, x1, y1) in found[:12]:
        print(f"  {name:<11}{zh}：x {x0:.3f} – {x1:.3f}，y {y0:.3f} – {y1:.3f}")
    if found:
        raise Wrong(f"{len(found)} 处不合规则")
    L = planes(rects, recog.USE)
    dev = recog.netlist(L, names)
    for k, w, length, a, g, b in dev:
        print(f"  认出来：{k}，W = {w:g}，L = {length:g}，源漏接 {a} 和 {b}，栅接 {g}")
    if len(dev) != 1:
        raise Wrong(f"要一个晶体管，认出来 {len(dev)} 个")
    k, w, length, a, g, b = dev[0]
    if (k, w, length) != ("pfet_01v8_hvt", 1.0, 0.15):
        raise Wrong(f"要的是 pfet_01v8_hvt，W = 1，L = 0.15；这是 {k}，W = {w:g}，L = {length:g}")
    if not L["psdm"] & (L["diff"] - L["poly"]) or (L["diff"] - L["poly"]) - L["psdm"]:
        raise Wrong("P 管的源漏要整个盖着 psdm")
    if len({a, g, b}) != 3:
        raise Wrong("源、漏、栅不能连在一起")
    touch = {n: [p for p in L["li1"].islands() if any(h & p for h in (L["licon"] & q).islands())] for n, q in (("sd", L["diff"] - L["poly"]), ("g", L["poly"]))}
    if len(touch["sd"]) != 2 or len(touch["g"]) != 1:
        raise Wrong("源、漏、栅各要有一个接触孔，上面盖着各自的局部互连")
    well = [t for t in L["tap"].islands() if not t - L["nwell"] and not t - L["nsdm"] and t & L["licon"] & L["li1"]]
    if not well:
        raise Wrong("N 阱里要有一个抽头：tap，盖 nsdm，有接触孔和局部互连")


# ───────────────────────── rule ─────────────────────────
def rule(path: Path) -> None:
    m = module(path)
    good = draw.load(HERE / "broken" / "good.txt")[0]
    rnd, cases = random.Random(11), []

    def moved(change) -> list:
        return [change(r) for r in good if change(r)]
    cases.append(("没有错的那一份", good))
    for gap in (0.05, 0.055, 0.02, 0.08):                                # 漏极的接触孔离栅极 gap
        x = round(0.490 + gap, 3)
        cases.append((f"接触孔离栅极 {gap:g}", moved(lambda r: ("licon", x, r[2], round(x + 0.17, 3), r[4], False) if r[:2] == ("licon", 0.575) else r)))
    for over in (0.10, 0.095, 0.05, 0.12):                               # npc 四面多出 over
        cases.append((f"npc 多出 {over:g}", moved(lambda r: ("npc", round(0.33 - over, 3), round(0.93 - over, 3), round(0.5 + over, 3), round(1.1 + over, 3), False) if r[0] == "npc" else r)))
    side = rnd.choice((1, 2, 3, 4))                                      # 只有一边不够
    cases.append(("npc 有一边只多出 0.06", moved(lambda r: tuple(v + (0.04 if k == side and k < 3 else -0.04 if k == side else 0) if k in (1, 2, 3, 4) else v for k, v in enumerate(("npc", 0.23, 0.83, 0.60, 1.20, False))) if r[0] == "npc" else r)))
    cases.append(("没有画 npc", [r for r in good if r[0] != "npc"]))
    for name, ref in (("gate_contact", EXTRA[0]), ("npc_over", EXTRA[1])):
        mine = getattr(m, name)
        for title, rects in cases:
            L = planes(rects, mini.LAYERS)
            got, want = mine(L, *ref[2]), ref[1](L, *ref[2])
            if not hasattr(got, "islands"):
                raise Wrong(f"{name} 要返回一张黑白图（Plane），犯规的地方是 1；现在返回 {got!r}")
            if bool(got) != bool(want):
                raise Wrong(f"{name}：{title}，应当{'报错' if want else '不报错'}，你的{'报了' if got else '没有报'}")
        print(f"  {name}（{ref[0]}）：{len(cases)} 份小版图，报与不报都对")


def main() -> int:
    name, path = sys.argv[1], Path(sys.argv[2])
    try:
        {"where": where, "pick": pick, "ohm": ohm, "fet": fet, "rule": rule}[name](path)
    except (Wrong, draw.Bad) as e:
        print(f"FAIL  {name}：{e}")
        return 1
    print(f"PASS  {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

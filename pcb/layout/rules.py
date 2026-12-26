#!/usr/bin/env python3
"""自己写的规则检查：该连的连上了没有，不该连的隔得够不够远，工厂做不做得出来。不需要 KiCad。

    rules.py count4               查 pcb/flow 布好的板
    rules.py --bugs               把 count4 改坏九次，每次只坏一处，看查不查得出；和 KiCad 说的放在一起
    rules.py --bugs --kicad       同上，并且让 KiCad 当场再查一遍（没有装就跳过）
    rules.py count4 --routes 文件     查另一份布线结果，.json 或者一行一样东西的 .txt

规则的数字从 KiCad 的工程文件（.kicad_pro）里读，两个裁判拿的是同一本规则。
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import sys
from pathlib import Path

from parts import FLOW, HERE, Desk, walls, wide


# ---- 每一样铜都是一个多边形，再描胖一圈 ------------------------------------------------------
class Copper:
    """pts：一个点（过孔）、一条线段（走线）、一个多边形（焊盘）；r：往外描胖多少。"""

    def __init__(self, net: str, sides: str, name: str, pts: list, r: float):
        self.net, self.sides, self.name, self.pts, self.r = net, sides, name, pts, r
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        self.box = min(xs) - r, min(ys) - r, max(xs) + r, max(ys) + r
        n = len(pts)
        self.edges = [(pts[i], pts[(i + 1) % n]) for i in range(n if n > 2 else max(1, n - 1))]


def gap(a: Copper, b: Copper) -> float:
    """两块铜的边缘隔多远；碰上了就是负数。"""
    if inside(a.pts[0], b.pts) or inside(b.pts[0], a.pts):
        return -a.r - b.r
    return min(apart(*p, *q) for p in a.edges for q in b.edges) - a.r - b.r


def apart(p, q, u, v) -> float:
    """两条线段之间多远：相交就是 0，不相交，最近的地方一定在某个端点上。"""
    if turn(p, q, u) * turn(p, q, v) < 0 and turn(u, v, p) * turn(u, v, q) < 0:
        return 0.0
    return min(to_line(p, u, v), to_line(q, u, v), to_line(u, p, q), to_line(v, p, q))


def turn(a, b, c) -> float:
    """c 在 a → b 的哪一边：正、负是两边，0 在线上。"""
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def to_line(p, a, b) -> float:
    """点到线段。"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n)) if n else 0.0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def inside(p, ring) -> bool:
    """往右画一条射线，穿过奇数条边就是在里面。"""
    odd = False
    for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
        if (y0 > p[1]) != (y1 > p[1]) and p[0] < x0 + (p[1] - y0) * (x1 - x0) / (y1 - y0):
            odd = not odd
    return odd


def pieces(board: dict, routes: dict) -> list[Copper]:
    """板上所有的铜。"""
    out = []
    for p in board["pads"]:
        if "ring" in p:
            pts, r = [tuple(q) for q in p["ring"]], 0.0
        else:                                          # 圆角矩形：四个角往里收 r，再描胖 r
            (x, y), (w, h), r, a = p["at"], p["size"], p["radius"], math.radians(p["angle"])
            u, v, c, s = w / 2 - r, h / 2 - r, math.cos(a), math.sin(a)
            pts = [(x + i * c + j * s, y - i * s + j * c) for i, j in ((-u, -v), (u, -v), (u, v), (-u, v))]
        out.append(Copper(p["net"], "FB" if p["through"] else p["side"], f"{p['ref']}.{p['pad']}", pts, r))
    out += [Copper(t["net"], t["side"], "线", [tuple(t["a"]), tuple(t["b"])], t["width"] / 2)
            for t in routes["tracks"]]
    return out + [Copper(v["net"], "FB", "过孔", [tuple(v["at"])], v["size"] / 2) for v in routes["vias"]]


# ---- 裁判 ------------------------------------------------------------------------------------
def neighbours(things: list[Copper]):
    """同一面上、相距不到 0.5 mm 的，两两配对。从左往右扫，离得远的不用比。"""
    order = sorted(things, key=lambda c: c.box[0])
    for k, a in enumerate(order):
        for c in order[k + 1:]:
            if c.box[0] > a.box[2] + 0.5:
                break
            if set(a.sides) & set(c.sides) and a.box[1] < c.box[3] + 0.5 and c.box[1] < a.box[3] + 0.5:
                yield a, c


def judge(desk: Desk, routes: dict, planes: dict | None = None) -> list[tuple[str, str]]:
    """[(哪一条规则, 说明)]，空的就是好板。planes 不写，就是这块板自己的内层铜皮。"""
    limits = project(desk)["board"]["design_settings"]["rules"]
    need = {n: desk.rules[walls.class_of(n, desk.b.PATTERNS)]["clearance"] for n in desk.board["nets"]}
    things = pieces(desk.board, routes)
    bad = []
    for a, c in neighbours(things):
        if a.net == c.net or "." in a.name and a.name.split(".")[0] == c.name.split(".")[0]:
            continue                                   # 自己人；或者同一个封装里的两块焊盘，不归布线管
        least, got = max(need.get(a.net, 0), need.get(c.net, 0)), gap(a, c)
        if got < least - 1e-4:
            bad.append(("短路" if got < 1e-6 else "间距",
                        f"{say(a)} 和 {say(c)} " + ("碰在一起" if got < 1e-6 else f"只隔 {got:.3f} mm，应当有 {least:g}")))
    bad += opens(things, desk.b.PLANES if planes is None else planes)
    # 工厂做不做得出来
    w, h = desk.board["size"]
    for c in things:
        edge = min(c.box[0], c.box[1], w - c.box[2], h - c.box[3])
        if edge < limits["min_copper_edge_clearance"] - 1e-4:
            bad.append(("板边", f"{say(c)} 离板边 {edge:.2f} mm"))
        if c.name == "线" and 2 * c.r < limits["min_track_width"] - 1e-9:
            bad.append(("线宽", f"{say(c)} 只有 {2 * c.r:g} mm 宽"))
    holes = [(v["at"], v["drill"], "过孔") for v in routes["vias"]]
    holes += [(q["at"], q["drill"], "元件孔") for q in desk.board["holes"]]
    for v in routes["vias"]:
        rim = (v["size"] - v["drill"]) / 2
        if rim < limits["min_via_annular_width"] - 1e-9:
            bad.append(("铜环", f"{v['net']} 在 ({v['at'][0]:.1f}, {v['at'][1]:.1f}) 的过孔，孔边只剩 {rim:.3f} mm 铜"))
    for k, (p, d, n) in enumerate(holes):
        for q, e, m in holes[k + 1:]:
            wall = math.dist(p, q) - (d + e) / 2
            if wall < limits["min_hole_to_hole"] - 1e-9:
                bad.append(("孔距", f"({p[0]:.1f}, {p[1]:.1f}) 的{n}和旁边的{m}，孔壁之间只剩 {wall:.2f} mm"))
    return bad


def say(c: Copper) -> str:
    """指给人看：哪个网络的什么，在哪里。"""
    x, y = centre(c)
    return (c.net or "空脚") + (f" 的 {c.name}" if "." in c.name else f" 在 ({x:.1f}, {y:.1f}) 的{c.name}")


def opens(things: list[Copper], planes: dict) -> list[tuple[str, str]]:
    """同一个网络的焊盘是不是连成了一块。穿到内层、碰到自己那片铜皮的，也算连在一起。"""
    boss = {id(c): c for c in things}                  # 并查集：连在一起的铜，跟着同一个头

    def head(c):
        while boss[id(c)] is not c:
            c = boss[id(c)]
        return c

    for a, c in neighbours(things):
        if a.net == c.net and a.net and gap(a, c) < 1e-6:
            boss[id(head(a))] = head(c)
    teams: dict[str, dict] = {}
    for c in things:
        if c.net:
            team = teams.setdefault(c.net, {}).setdefault(id(head(c)), [False, []])
            team[0] |= c.sides == "FB" and c.net in planes and lands(centre(c), *planes[c.net])
            team[1] += [c.name] if "." in c.name else []
    bad = []
    for net, q in sorted(teams.items()):
        loose = [names for down, names in q.values() if names and not down]
        whole = len(loose) + any(down for down, _ in q.values())
        if whole > 1:
            one = sorted(set(min(loose, key=len)))
            bad.append(("断路", f"{net} 断成 {whole} 块，其中一块是 {' '.join(one[:4])}"))
    return bad


def lands(at, ring, holes) -> bool:
    """在 at 穿过内层，碰不碰得到自己那片铜皮：要落在 ring 里面、holes 外面，离边界 0.5 mm。"""
    def far(q):
        return min(to_line(at, u, v) for u, v in zip(q, q[1:] + q[:1])) >= 0.5

    return ((ring is None or inside(at, ring) and far(ring))
            and all(not inside(at, q) and far(q) for q in holes))


def centre(c: Copper) -> tuple[float, float]:
    return (c.box[0] + c.box[2]) / 2, (c.box[1] + c.box[3]) / 2


def project(desk: Desk) -> dict:
    return json.loads((desk.b.OUT / f"{desk.b.NAME}.kicad_pro").read_text(encoding="utf-8"))


# ---- 布线结果写成文字：一行一样东西 ----------------------------------------------------------
def to_text(routes: dict) -> str:
    rows = [f"{t['net']:<16}{'正反'['FB'.index(t['side'])]}  {t['width']:<5g} "
            f"{t['a'][0]:5g} {t['a'][1]:5g}   {t['b'][0]:5g} {t['b'][1]:5g}" for t in routes["tracks"]]
    rows += [f"{v['net']:<16}孔  {v['size']:<5g} {v['drill']:5g}         {v['at'][0]:5g} {v['at'][1]:5g}"
             for v in routes["vias"]]
    return "\n".join(rows) + "\n"


def from_text(text: str) -> dict:
    out: dict = {"tracks": [], "vias": []}
    for line in text.splitlines():
        q = line.split("#")[0].split()
        if not q:
            continue
        net, kind, *num = q[0], q[1], *map(float, q[2:])
        if kind == "孔":
            out["vias"].append({"net": net, "size": num[0], "drill": num[1], "at": num[2:4]})
        else:
            out["tracks"].append({"net": net, "side": "FB"["正反".index(kind)], "width": num[0],
                                  "a": num[1:3], "b": num[3:5]})
    return out


def read_routes(f: Path) -> dict:
    text = f.read_text(encoding="utf-8")
    return json.loads(text) if f.suffix == ".json" else from_text(text)


# ---- 九处毛病 --------------------------------------------------------------------------------
def pick(r: dict, net: str) -> dict:
    """这个网络最长的一段。"""
    return max((t for t in r["tracks"] if t["net"] == net), key=lambda t: math.dist(t["a"], t["b"]))


def near(r):
    pick(r, "+3V3")["width"] = 0.6                     # 电源画粗了一点，离 U2 的一排脚就近了


def short(r):
    t = copy.deepcopy(pick(r, "/CLK"))                 # 多画了一段，压在别人身上
    t["a"][0] += 1.1
    t["b"][0] += 1.1
    r["tracks"].append(t)


def gone(r):
    r["tracks"].remove(pick(r, "/Q2"))                 # 少画了一段


def no_via(r):
    r["vias"].remove(next(v for v in r["vias"] if v["net"] == "/CLR_N"))       # 正反两段线都在，中间没有孔


def thin(r):
    pick(r, "GND")["width"] = 0.08


def rim(r):
    t = pick(r, "GND")                                 # 从插座的地脚往左拉一根，快到板边了
    r["tracks"].append({**t, "side": "F", "a": [4.0, 7.04], "b": [0.35, 7.04]})


def ring(r):
    next(v for v in r["vias"] if v["net"] == "+3V3")["size"] = 0.5            # 孔还是 0.35


def close(r):
    v = next(v for v in r["vias"] if v["net"] == "+3V3")
    r["vias"].append({**v, "at": [v["at"][0] + 0.45, v["at"][1]]})             # 旁边再打一个，孔壁快连上了


def tail(r):
    t = pick(r, "/Q3")                                 # 线头：从信号线上岔出去一截，哪里也不去
    r["tracks"].append({**t, "a": list(t["b"]), "b": [t["b"][0] + 0.7, t["b"][1] + 0.7]})


BUGS = [("靠得太近", near), ("压在别人身上", short), ("少一段线", gone), ("少一个过孔", no_via),
        ("一段线太细", thin), ("离板边太近", rim), ("铜环太窄", ring), ("两个孔太近", close),
        ("多出一截线头", tail)]


def spoiled(desk: Desk, change) -> dict:
    r = json.loads((desk.b.OUT / "routes.json").read_text(encoding="utf-8"))
    change(r)
    return r


def ask_kicad(rows: list[tuple[str, dict]]) -> dict:
    """让 KiCad 把每一份坏的布线做成板，再查一遍。返回 {名字: [它报的种类, …]}。"""
    import shutil

    from lib import check, kicad
    kicad.home = HERE / "build" / "kicad_home"
    kicad.need("让 KiCad 来查")
    out, src = {}, Desk("count4").b.OUT
    for k, (name, routes) in enumerate(rows):
        d = HERE / "build" / "kicad" / str(k)
        d.mkdir(parents=True, exist_ok=True)
        for f in ("count4.kicad_pro", "count4.net", "count4.kicad_sch"):
            shutil.copyfile(src / f, d / f)
        (d / "routes.json").write_text(json.dumps(routes), encoding="utf-8")
        for step in ("place", "finish"):
            kicad.must(kicad.py(FLOW / "kipcb.py", step, "count4", d), step)
        said = check.board(d / "count4.kicad_pcb")
        out[name] = sorted({kind for part in said.values() for _, kind, _ in part})
        print(f"  KiCad　{wide(name, 18)}{'，'.join(out[name]) or '没有报'}", flush=True)
    return out


def bugs(live: bool) -> int:
    desk, f = Desk("count4"), HERE / "data" / "kicad_bugs.json"
    rows = [("好板", spoiled(desk, lambda r: None))] + [(n, spoiled(desk, c)) for n, c in BUGS]
    if live:
        said = ask_kicad(rows)
        if "--save" in sys.argv:
            f.write_text(json.dumps(said, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    said = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    print("  改坏了哪里            我们说        KiCad 说")
    ok = True
    for name, routes in rows:
        mine = "，".join(dict.fromkeys(k for k, _ in judge(desk, routes)))
        print(f"  {wide(name, 22)}{wide(mine or '没有报', 14)}{'，'.join(said.get(name, ['？'])) or '没有报'}")
        ok &= bool(mine) == (name not in ("好板", "多出一截线头"))
    print("PASS  好板没有误报；九处里查出八处，线头这一条我们没有写" if ok else "FAIL  和预想的不一样")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("board", nargs="?", default="count4")
    ap.add_argument("--routes")
    ap.add_argument("--bugs", action="store_true")
    ap.add_argument("--kicad", action="store_true")
    ap.add_argument("--save", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.bugs:
        return bugs(a.kicad)
    desk = Desk(a.board)
    routes = read_routes(Path(a.routes) if a.routes else desk.b.OUT / "routes.json")
    bad = judge(desk, routes)
    for kind, text in bad[:12]:
        print(f"  {kind}　{text}")
    n = len(pieces(desk.board, routes))
    print(f"{'FAIL' if bad else 'PASS'}  {a.board}：{n} 块铜，" + (f"{len(bad)} 处不合规则" if bad else "没有一处不合规则"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

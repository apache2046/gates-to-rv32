"""检查“从网表到版图”一章的练习：python3 ex/check_gds.py 名字 文件。通过时打印 PASS 并以 0 退出。"""
import importlib.util
import json
import random
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
GDS = HERE.parent
sys.path.insert(0, str(GDS.parents[1] / "tools"))


def load(path: Path):
    """把读者写的 .py 当成模块读进来。"""
    spec = importlib.util.spec_from_file_location("answer", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def done(name: str, bad: list[str]) -> int:
    for x in bad:
        print("  ✗ " + x)
    print(f"FAIL  {name}：{len(bad)} 处不对" if bad else f"PASS  {name}")
    return 1 if bad else 0


# ───────────────────────────────── floorplan ─────────────────────────────────
WANT = {   # 答案, 容许差多少, 常见的错误答案 → 提示
    "做完时的单元面积": (65000, 1, {69333.3: "加 25% 是乘 1.25，不是除以 0.75", 52000: "忘了后面几步加的 25%"}),
    "core 面积": (100000, 200, {42250: "应当除以利用率，不是乘", 80000: "忘了后面几步加的 25%"}),
    "core 边长": (316.2, 0.35, {158.1: "边长是面积开平方，不用再除以 2"}),
    "行数": (116, 0.1, {117: "116.26 行只放得下 116 行"}),
    "芯片面积": (0.116, 0.0012, {0.1: "四边还各有 12 µm", 0.108: "两边都要加，一共加 24 µm", 0.107: "两边都要加，一共加 24 µm"}),
    "提到 80%": (0.0955, 0.0008, {0.081: "四边还各有 12 µm", 0.094: "先算新的 core，再加四边", 0.0926: "先算新的 core，再加四边"}),
}


def floorplan(path: Path) -> int:
    got = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*(.+?)\s*=\s*([^#]*)", line.split("#")[0])
        if m:
            got[m[1]] = m[2].strip().replace(",", "").replace("，", "")
    bad = []
    for k, (v, tol, traps) in WANT.items():
        s = got.get(k, "")
        try:
            x = float(s)
        except ValueError:
            bad.append(f"{k}：还没有填" if s in ("", "?", "？") else f"{k}：看不懂 “{s}”，只写数字")
            continue
        if abs(x - v) > tol:
            tip = next((t for w, t in traps.items() if abs(x - w) <= max(tol, abs(w) * 0.004)), "")
            bad.append(f"{k}：{s} 不对" + (f"。{tip}" if tip else ""))
    return done("floorplan", bad)


# ───────────────────────────────── wirelen ─────────────────────────────────
def wirelen(path: Path) -> int:
    from gds import BUILD
    from gds_read import read_def, read_lef
    from setup_gds import PDK, PDK_ROOT
    fin = BUILD / "counter" / "run" / "final"
    if not (fin / "metrics.json").exists():
        print("FAIL  wirelen：还没有计数器的版图，先运行 make gds D=counter")
        return 1
    a, bad = load(path), []
    for pts, want in (([(2, 2), (6, 8), (11, 4), (14, 9)], 19), ([(5, 5), (5, 9)], 4), ([(3, 7)], 0)):
        if (got := a.half(pts)) != want:
            bad.append(f"half({pts})：给出 {got}，应当是 {want}")
    d = read_def(fin / "def" / "counter.def")
    for n, want in (("_02_", 6945), ("_01_", 10605)):
        if (got := a.length(d.nets[n].segs)) != want:
            bad.append(f"length：{n} 这根线给出 {got} nm，应当是 {want} nm")
    total = sum(a.length(n.segs) for n in d.nets.values())
    want = json.loads((fin / "metrics.json").read_text())["route__wirelength"]
    if round(total / 1000) != want:
        bad.append(f"全部线加起来 {total / 1000:.1f} µm，流程自己量的是 {want} µm")
    if not bad:
        lef = read_lef(PDK_ROOT / PDK / "libs.ref" / "sky130_fd_sc_hd" / "lef" / "sky130_fd_sc_hd.lef")

        def at(inst: str, pin: str) -> tuple[float, float]:
            """引脚的中心，nm。单元可能翻转过，先在单元自己的坐标里取中心，再翻。"""
            if inst == "PIN":
                _, x0, y0, x1, y1 = d.ports[pin]["rects"][0]
                return (x0 + x1) / 2, (y0 + y1) / 2
            i = d.insts[inst]
            m = lef.macros[i.cell]
            rs = m.pins[pin]["rects"] if isinstance(m.pins[pin], dict) else m.pins[pin]
            x = (min(r[1] for r in rs) + max(r[3] for r in rs)) / 2
            y = (min(r[2] for r in rs) + max(r[4] for r in rs)) / 2
            x, y = (m.w - x if i.orient in ("S", "FN") else x), (m.h - y if i.orient in ("S", "FS") else y)
            return i.x + x * 1000, i.y + y * 1000
        hp = {n.name: a.half([at(*p) for p in n.pins]) for n in d.nets.values() if len(n.pins) > 1}
        real = {n: a.length(d.nets[n].segs) for n in hp}
        worst = sorted(hp, key=lambda n: hp[n] - real[n])[:3]
        print(f"  {len(hp)} 根线，半周长一共 {sum(hp.values()) / 1000:.0f} µm，真的走了 {total / 1000:.0f} µm，长 {(total / sum(hp.values()) - 1) * 100:.0f}%")
        print("  绕得最多的三根：" + "，".join(f"{n}（{len(d.nets[n].pins)} 个引脚，{hp[n] / 1000:.1f} → {real[n] / 1000:.1f} µm）" for n in worst))
    return done("wirelen", bad)


# ───────────────────────────────── placer ─────────────────────────────────
PASS_AT, GOOD_AT = 330, 275


def placer(path: Path) -> int:
    pins, cells, nets, rows, cols = {}, [], [], 0, 0
    for line in (HERE / "placer_net.txt").read_text(encoding="utf-8").splitlines():
        w = line.split()
        if w[0] == "grid":
            rows, cols = int(w[1]), int(w[2])
        elif w[0] == "pin":
            pins[w[1]] = (float(w[2]), float(w[3]))
        elif w[0] == "cells":
            cells += w[1:]
        elif w[0] == "net":
            nets.append(w[1:])
    slots = [(r, c) for r in range(rows) for c in range(cols)]

    def total(pos: dict) -> float:
        out = 0.0
        for n in nets:
            ys, xs = [pos[k][0] for k in n], [pos[k][1] for k in n]
            out += max(ys) - min(ys) + max(xs) - min(xs)
        return out
    a, bad, ends = load(path), [], []
    for seed in (1, 2, 3):
        rng = random.Random(seed)
        s = slots[:]
        rng.shuffle(s)
        pos = {**pins, **dict(zip(cells, s))}
        first, t0 = total(pos), time.time()
        pos = a.improve(dict(pos), list(cells), list(slots), [list(n) for n in nets], rng)
        if not isinstance(pos, dict) or any(k not in pos for k in cells):
            bad.append("improve 要返回 pos，每个单元都在里面")
            break
        where = [pos[c] for c in cells]
        if any(p not in slots for p in where):
            bad.append("有单元摆到格子外面去了")
        if len(set(where)) != len(cells):
            bad.append(f"有 {len(cells) - len(set(where))} 个单元和别的单元摆在了同一格")
        if any(pos.get(k) != v for k, v in pins.items()):
            bad.append("引脚不能动")
        if bad:
            break
        ends.append(total(pos))
        print(f"  起点 {seed}：随便摆 {first:.0f}，你摆成 {ends[-1]:.0f}（{time.time() - t0:.1f} s）")
    if not bad:
        avg = sum(ends) / len(ends)
        if avg > PASS_AT:
            bad.append(f"平均 {avg:.0f}，要不超过 {PASS_AT}")
        else:
            print(f"  平均 {avg:.0f}。" + ("比只往好处走的办法都短，你一定让它偶尔走过回头路" if avg <= GOOD_AT else f"及格线是 {PASS_AT}；想再短，看看解答里怎样做到 {GOOD_AT} 以下"))
    return done("placer", bad)


if __name__ == "__main__":
    sys.exit({"floorplan": floorplan, "wirelen": wirelen, "placer": placer}[sys.argv[1]](Path(sys.argv[2])))

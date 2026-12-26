"""检查练习：python3 judge.py 名字 目录（ex 或 sol）。make ex-名字 用的就是它。

每一项先打印量出来、算出来的结果，再说合不合格；全部合格，最后一行是 PASS。
"""
import importlib.util
import sys
from pathlib import Path

import atlas
import board
import faults
import first
import five
import halve
import order
import oven
import pick
import wobble

HERE = Path(__file__).resolve().parent
ok = True


def verdict(good, text):
    global ok
    ok &= bool(good)
    print(("  ok    " if good else "  不对  ") + text)


def module(name, folder):
    """把练习的 .py 当模块读进来。"""
    spec = importlib.util.spec_from_file_location(name, HERE / folder / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def cart(folder):
    bad = order.cart(HERE / folder / "cart.csv", 5)
    for b in bad:
        verdict(False, b)
    verdict(not bad, f"{len(bad)} 处要改")


def found(folder):
    for line in (HERE / folder / "found.txt").read_text(encoding="utf-8").splitlines():
        if "=" not in line or line.startswith("#"):
            continue
        name, n = line.split("=")[0].split()
        said, b = line.split("=")[1].strip().upper(), board.load(name)
        f = faults.everything(b)[pick.which(b, faults.everything(b), int(n))]
        want = {q.upper() for q in f.get("open", ())} | {q.upper() for p in f.get("short", ()) for q in p} or {f["part"]}
        verdict(said in want, f"{name} 的 {n} 号板：" + (f"你说 {said}" + ("" if said in want else "，那里没有毛病") if said else "还没有写"))


def runs(folder):
    m = module("runs", folder)
    for p, n in ((0.5, 3), (0.2, 14), (0.1, 29)):
        x, want = m.fooled(p, n), wobble.dice(p, n)
        verdict(abs(x - want) < 0.012, f"每次有 {p:.0%} 的机会坏，连开 {n} 次都好：你算 {x:.3f}，掷两万次骰子是 {want:.3f}")
    for p, doubt in ((0.5, 0.05), (0.125, 0.05), (0.02, 0.05), (0.125, 0.01)):
        n, want = m.enough(p, doubt), wobble.needed(p, doubt)
        verdict(n == want, f"每次有 {p:.1%} 的机会坏，要把握 {1 - doubt:.0%}：你说连着 {n} 次" + ("" if n == want else "，少了" if n < want else "，多了"))


def recipe(folder):
    r, b = module("recipe", folder).RECIPE, board.load("g1")
    verdict(r["up"] <= 1.2 and r["down"] <= 1.5, f"每秒升 {r['up']} °C、降 {r['down']} °C，这只烤箱做得到")
    for off in (-5.0, 0.0, 5.0):
        got = oven.judge(oven.bake(b, oven.curve({**r, "peak": r["peak"] + off}), "toaster"), oven.PASTE[0])
        bad = [f"{g[0]}{g[5]}" for g in got if g[5]]
        tops = [g[1] for g in got]
        verdict(not bad, f"烤箱最高 {r['peak'] + off:.0f} °C，板上 {min(tops):.0f} – {max(tops):.0f} °C" + ("：" + "；".join(bad[:2]) if bad else "，各处都合格"))


def limits(folder):
    m, a, b = module("limits", folder), first.load("g1"), board.load("g1")
    names = [n for step in first.G1 for n in first.names(step)]
    good, col = dict(zip(a["names"], a["good"])), {n: k for k, n in enumerate(a["names"])}
    lim = []
    for step in first.limits(a, "g1"):
        for n, lo, hi in step:                                               # 灯、USB、flash 只有对和不对，不用你定
            lim.append((lo, hi) if " 灯 " in n or n in ("USB 认出", "flash 编号") else tuple(m.limits(n, good[n])))
    wrong = {}
    for seed in range(1000, 1030):
        for n, x, (lo, hi) in zip(names, five.readings(b, None, five.luck(b, seed)), lim):
            if not lo <= x <= hi:
                wrong.setdefault(n, []).append(first.say(n, x))
    for n, x in wrong.items():
        verdict(False, f"冤枉了好板子：{n} 有 {len(x)} 块不合你的范围，比如 {x[0]}")
    verdict(not wrong, "三十块好板子，一块也没有冤枉" if not wrong else f"三十块好板子里，{len(wrong)} 个读数冤枉了人")
    got = sum(any(not lo <= r[col[n]] <= hi for n, (lo, hi) in zip(names, lim)) for r in a["rows"])
    verdict(got >= 415, f"{len(a['rows'])} 种毛病抓住 {got} 种（要 415）")


def choose(folder):
    m, a = module("choose", folder), atlas.load("count4")
    rows, names, good = a["rows"], a["names"], a["good"]
    who = [k for k, r in enumerate(rows) if not all(atlas.same(x, y, n) for x, y, n in zip(r, good, names))]
    used, out = {}, {}

    def play(left, depth):
        """一堆嫌疑，照你的办法一直量下去。"""
        if len(left) <= halve.FEW or halve.twins(rows, left, names) or depth >= 40:
            for k in left:
                out[k] = depth
            return
        c = used.setdefault(frozenset(left), m.choose(list(left), names, lambda c: halve.piles(rows, left, c, names[c])))
        for p in halve.piles(rows, left, c, names[c]):
            play(p, depth + 1)
    play(who, 0)
    mean, most = halve.mean(out), max(out.values())
    verdict(mean <= 4.0, f"{len(who)} 种毛病，平均 {mean:.1f} 表（要 4.0 以内），最多 {most} 表" + ("，量了四十表还没有完的不再等" if most >= 40 else ""))


if __name__ == "__main__":
    what, where = sys.argv[1:3]
    {"cart": cart, "found": found, "runs": runs, "recipe": recipe, "limits": limits, "choose": choose}[what](where)
    print(f"PASS  练习 {what}" if ok else f"FAIL  练习 {what}：看上面写着“不对”的行")
    sys.exit(0 if ok else 1)

"""从布好的板子上读一根网：在哪里分岔，每一段多长。

    python3 net.py                 我们板子上的 SCK，一段一行
    python3 net.py --net first     板子第一次布好时的样子（data/first.csv）

板子是 pcb/g1/out 里的那一块。它重新布过，这里读到的就跟着变，不用抄数。
把铜线切成一张图，是 pcb/flow/lib/paths.py 做的；这里从起点走一遍，把图收成一棵树，中途不分岔的点都跳过。
"""
import itertools
import json
import re
import sys
from pathlib import Path

from show import answer, given, rows, table

HERE = Path(__file__).resolve().parent
BOARD = HERE.parent / "g1" / "out"
sys.path.insert(0, str(HERE.parent / "flow"))
from lib import paths                                                  # noqa: E402

sys.path.pop(0)
PINS = {r["ref"]: r for r in rows("pins.csv")}


def read(name):
    return json.loads((BOARD / name).read_text(encoding="utf-8"))


def tree(name, start):
    """一根网收成一棵树：[(从哪里, 到哪里, 几毫米)]。start 是起点的那只引脚，例如 "R50.2"。"""
    near = paths.Net(read("board.json"), read("routes.json"), "/" + name).near
    far, kids, todo = {}, {}, [(0.0, start, None)]     # 每个点离起点多远；从它再往外是哪些点
    while todo:                                        # 近的先走到
        todo.sort(key=lambda t: t[0])
        mm, spot, before = todo.pop(0)
        if spot not in far:
            far[spot] = mm
            kids.setdefault(before, []).append(spot)
            todo += [(mm + d, q, spot) for q, d, _ in near[spot] if q not in far]
    found, count = [], itertools.count(1)

    def grow(spot, last, at):
        here, out = [spot], []                         # 挨在一起（0 mm）的点算同一个地方
        for s in here:
            for q in kids.get(s, ()):
                (here if far[q] - far[spot] < 1e-6 else out).append(q)
        pins = [s.split(".")[0] for s in here if isinstance(s, str)]       # 引脚是字，别的点是坐标
        if pins or len(out) > 1:
            me = pins[0] if pins else f"岔口{next(count)}"
            if last:
                found.append((last, me, far[spot] - at))
            last, at = me, far[spot]
        for q in out:
            grow(q, last, at)
    grow(start, "", 0.0)
    return found


def far(name, ref):
    """沿着铜，从这根网的驱动脚走到零件 ref 有几毫米。板子自己的统计里就有。"""
    to = read("stats.json")["paths"][name]["to"]
    return next(v["mm"] for pin, v in to.items() if pin.split(".")[0] == ref)


def ohms(ref):
    """图纸上这只电阻是几欧。"""
    text = (BOARD / "g1.net").read_text(encoding="utf-8")
    number, kilo = re.search(rf'\(ref "{ref}"\)\s*\(value "([\d.]+)([Rk]?)"\)', text).groups()
    return float(number) * (1000 if kilo == "k" else 1)


def sck(which=""):
    """SCK：(U1 到电阻的毫米数, 电阻几欧, 电阻后面的树)。which = "first" 是第一次布好的样子，那时没有电阻。"""
    if which == "first":
        return 0.0, 0.0, [(r["a"], r["b"], r["mm"]) for r in rows("first.csv")]
    return far("SCK_U1", "R50"), ohms("R50"), tree("QSPI_SCK", "R50.2")


def main():
    lead, r, net = sck(given("--net"))
    total = lead + sum(mm for *_, mm in net)
    if answer({"lead": lead, "ohms": r, "tree": net, "total": total}):
        return
    print(f"SCK 一共 {total:.1f} mm。" + (f"离开 U1 {lead:.1f} mm 就过 R50（{r:g} Ω）" if lead else "那时没有电阻"))
    table(("从", "到", "", "mm"), [(a, b, PINS[b]["name"] if b in PINS else "", f"{mm:.1f}") for a, b, mm in net])


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""检查 out/ 里的整块板，不需要 KiCad。约一分钟。

1 从 board.json 重新布一遍线，要和 routes.json 一个字节也不差：图和数都从它来。
2 自己的规则检查：间距、连通、器件有没有叠在一起。
3 采购清单和网表对得上；网表变成的 SystemVerilog 和收着的那一份一样；器件的身体一个不少。
4 插座的孔：送去工厂的钻孔文件和厂家的图纸对得上，离板边也一样远。
5 上面几样要真的会报错：剪断一根线、挪近一根线、少买一种、少一个身体、换一种 VGA 插座，各试一次。
"""
import copy
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE.parent / "flow"), str(HERE), str(HERE / "tests")]
import drawings  # noqa: E402
from lib import board, bom, drc, net2sv, netlist, router, walls  # noqa: E402

bad = 0


def say(ok: bool, words: str) -> None:
    global bad
    bad += not ok
    print(f"  {'对' if ok else '不对'}  {words}")


def main() -> int:
    b = board.load(str(HERE / "g1.py"))
    d, r = (json.loads((b.OUT / f).read_text(encoding="utf-8")) for f in ("board.json",
                                                                          "routes.json"))
    rules = board.rules(b)

    w = walls.Walls(d, rules, b.PATTERNS, b.PLANES, b.VIAS, b.WIRES, b.GRID)
    again = router.Router(w, b.HURRY, say=lambda *_: None)
    done = again.run()
    say(done and again.result() == r, f"重新布线：{len(r['tracks'])} 段线，{len(r['vias'])} 个过孔，和收着的一样")

    def judge(routes):
        return drc.judge(d, routes, rules, b.PATTERNS, b.PLANES)

    faults = judge(r) + drc.overlaps(d)
    say(not faults, f"间距、连通、重叠：报了 {len(faults)} 处")
    cut, near = copy.deepcopy(r), copy.deepcopy(r)
    k = next(i for i, t in enumerate(cut["tracks"]) if t["net"].endswith("QSPI_SCK"))
    cut["tracks"].pop(k)
    say(any("没有连上" in t for t in judge(cut)), "剪断时钟线，查得出来")
    pair = [t for t in near["tracks"] if t["net"] == "/USB_DP" and t["a"][1] == t["b"][1] == 27.25]
    pair[0]["a"][1] = pair[0]["b"][1] = 27.15          # USB 的两根线本来隔 0.2 mm，规则是 0.13
    say(any("间距 0.100" in t for t in judge(near)), "一根 USB 线挪近 0.1 mm，查得出来")

    net = b.OUT / "g1.net"
    rows = bom.collect(b.PARTS, net)
    say(True, f"采购清单：{len(rows)} 种，{sum(q['只数'] for q in rows)} 只，{bom.cost(rows):.2f} 美元")
    short = b.BUILD / "short.csv"
    short.parent.mkdir(parents=True, exist_ok=True)
    text = b.PARTS.read_text(encoding="utf-8")
    short.write_text(re.sub(r"(?m)^RGB,.*\n", "", text), encoding="utf-8")
    try:
        bom.collect(short, net)
        say(False, "少买一种，没有查出来")
    except SystemExit as e:
        say("D1" in str(e), "少买一种，查得出来")

    sv = (b.OUT / "g1_board.sv").read_text(encoding="utf-8")
    say(net2sv.convert(b, net) == sv, "网表 -> SystemVerilog，和收着的一样")
    comps, _ = netlist.read(net)
    need = {ref for ref in comps if not re.match(r"TP|H\d", ref)}
    have = {p["ref"] for p in json.loads((b.OUT / "bodies.json").read_text(encoding="utf-8"))}
    say(need == have, f"画三维图用的身体：{len(have)} 个")
    say(need != have - {"U1"}, "少一个身体，查得出来")

    holes = drawings.drilled(b.OUT / "fab")
    wrong = drawings.compare(holes)
    n = sum(len(s[3]) for s in drawings.SOCKETS.values())
    say(not wrong, f"插座的 {n} 个孔和厂家的图纸对：{len(wrong)} 个不一样")
    print("".join(f"        {t}\n" for t in wrong[:4]), end="")
    paper, side, mid, _ = drawings.SOCKETS["J2"]
    other = {"J2": (paper, side, mid, drawings.vga(rows=1.90, edge=3.03, drill=1.00))}
    say(len(drawings.compare(holes, other)) > 14, "换成三排相隔 1.90 的那种 VGA 插座，查得出来")
    print(f"{'FAIL' if bad else 'PASS'}  整块板 G1：{bad} 样不对")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

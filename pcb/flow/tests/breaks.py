#!/usr/bin/env python3
"""每一道检查都要抓得住错：把 count4 故意弄坏九次，检查必须报出来，而且报的是那一种。要用 KiCad 10。

    breaks.py            结果在 build/breaks/<名字>/，可以用 KiCad 打开看

先做一块好板当对照：它什么也不该报。最后还有第十种错，ERC、对照、DRC 都看不出，只有仿真知道。
"""
import copy
import json
import math
import shutil
import sys
from pathlib import Path

FLOW = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(FLOW))
import sim  # noqa: E402
from lib import board, check, kicad, project  # noqa: E402
from lib.kicad import must, py  # noqa: E402

b = board.load("count4")
OUT, GOOD = FLOW / "build" / "breaks", FLOW / "build" / "breaks" / "good"
missed = 0


def say(name: str, caught: bool, words: list) -> None:
    global missed
    missed += not caught
    first = words[0] if words else "什么也没有报"
    print(f"  {'抓住了' if caught else '漏掉了'}  {name}：{first[:110]}", flush=True)


# ---- 画图 ------------------------------------------------------------------------------------
def draw(name: str, before=None, after=None) -> dict:
    """before 改描述，图跟着变；after 在画好以后改，图和描述就对不上了。"""
    folder = OUT / name
    s = b.schematic()
    if before:
        before(s)
    project.write(folder, s.name, b.CLASSES, b.PATTERNS)
    s.finish()
    if after:
        after(s)
    f = folder / f"{s.name}.kicad_sch"
    f.write_text(s.dump(), encoding="utf-8")
    return check.schematic(s, f)


def part(s, ref):
    return next(p for p in s.parts if p.ref == ref)


def no_flags(s):                                       # 忘了说明电从插座来
    s.parts = [p for p in s.parts if not p.ref.startswith("#FLG")]


def two_outputs(s):                                    # 计数器的进位输出也接到时钟线上
    part(s, "U2").nets["15"] = "CLK"


def loose_wire(s):                                     # 第一个灯那一行的线全擦掉
    y = 13 * 2.54
    s.wires = [w for w in s.wires if not (w[0][1] == w[1][1] == y and w[0][0] > 58 * 2.54)]


def other_pins(s):                                     # 描述里两只脚换了，图没有重画
    u = part(s, "U2")
    u.nets["12"], u.nets["13"] = u.nets["13"], u.nets["12"]


def label_on_text(s):                                  # 网络名写到芯片上去了
    s.label("CLK", 26, 25)


DRAWINGS = [                                           # 名字，在哪一步弄坏，应当由谁报、报什么
    ("没有写电从哪里来", {"before": no_flags}, "erc", "power_pin_not_driven"),
    ("两个输出接在一起", {"before": two_outputs}, "erc", "pin_to_pin"),
    ("线断了一段", {"after": loose_wire}, "diff", "断成"),
    ("描述改了，图没有改", {"after": other_pins}, "diff", "Q"),
    ("网络名压着芯片", {"before": label_on_text}, "ugly", "CLK"),
]


# ---- 布板 ------------------------------------------------------------------------------------
def make(folder: Path, spoil=None, sch: Path = GOOD) -> dict:
    """用 good 的网表和 out/count4 的布线做一块板，spoil 改布线，sch 换原理图。"""
    folder.mkdir(parents=True, exist_ok=True)
    for f in ("count4.kicad_pro", "count4.net"):
        if folder != GOOD:
            shutil.copyfile(GOOD / f, folder / f)
    if folder != sch:
        shutil.copyfile(sch / "count4.kicad_sch", folder / "count4.kicad_sch")
    r = json.loads((b.OUT / "routes.json").read_text(encoding="utf-8"))
    if spoil:
        spoil(r)
    (folder / "routes.json").write_text(json.dumps(r), encoding="utf-8")
    for step in ("place", "finish"):
        must(py(FLOW / "kipcb.py", step, "count4", folder), step)
    return check.board(folder / "count4.kicad_pcb")


def extra_track(r):                                    # 多画一段：把最长的一段时钟线平移 1.1 mm，再画一遍
    clk = [t for t in r["tracks"] if t["net"] == "/CLK"]
    t = copy.deepcopy(max(clk, key=lambda t: math.dist(t["a"], t["b"])))
    t["a"][0] += 1.1
    t["b"][0] += 1.1
    r["tracks"].append(t)


def thin_track(r):                                     # 有一段画成了 0.08 mm，工厂做不出来
    r["tracks"][0]["width"] = 0.08


def lost_net(r):                                       # 忘了布 Q2
    r["tracks"] = [t for t in r["tracks"] if t["net"] != "/Q2"]


BOARDS = [
    ("多画一段，碰到别人", extra_track, "violations", "short"),
    ("线太细", thin_track, "violations", "track_width"),
    ("一个网络没有布", lost_net, "unconnected_items", "unconnected"),
]


def main() -> int:
    kicad.need("故意弄坏一块板，看检查抓不抓得住，")
    clean = draw("good")
    false_alarms = [f"{k}：{v[0]}" for k, v in {**clean, **make(GOOD)}.items() if v]
    print(f"  {'误报了' if false_alarms else '没有报'}  对照，一块好板  {(false_alarms or [''])[0]}", flush=True)
    for i, (name, kw, who, word) in enumerate(DRAWINGS):
        r = draw(f"sch{i + 1}", **kw)
        hits = [t for t in r[who] if word in t]
        say(name, bool(hits), hits or [f"报的是别的 {k}：{v[0]}" for k, v in r.items() if v])
    for i, (name, spoil, who, word) in enumerate(BOARDS):
        r = make(OUT / f"pcb{i + 1}", spoil)
        hits = [f"{t} {d}" for _, t, d in r[who] if word in t]
        say(name, bool(hits), hits or [f"报的是别的 {k}：{v[0]}" for k, v in r.items() if v])

    b.LAMPS = ["Q0", "Q2", "Q1", "Q3"]                 # 描述本身就错了：第二、第三个灯接反
    silent = not any(draw("lamps").values())
    r = make(OUT / "pcb4", sch=OUT / "lamps")          # 旧的板，新的原理图
    hits = [f"{t} {d}" for _, t, d in r["schematic_parity"] if t == "net_conflict"]
    say("板做好以后，原理图又改了", bool(hits), hits)
    rc, text = sim.simulate(b, folder="lamps", net=OUT / "lamps" / "count4.net")
    print(f"  第十种，描述本身写错（两个灯接反）：ERC 和对照{'一句话也没有' if silent else '居然报了'}；"
          f"仿真：{text[text.rfind('FAIL'):].split(chr(10))[0] if rc else '居然 PASS'}")
    ok = missed == 0 and not false_alarms and silent and rc != 0
    print(f"{'PASS' if ok else 'FAIL'}  breaks：前九种错漏掉 {missed} 种")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

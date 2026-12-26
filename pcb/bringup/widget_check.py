"""网页上的两个部件用 JavaScript 把算法又写了一遍。写错了页面照样好看，所以拿同样的问题和 Python 对。

    make widgets          要有 Node.js；没有就跳过
"""
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

import board
import faults
import oven
import webdata
from bench import Bench

HERE = Path(__file__).resolve().parent
WIDGETS = HERE.parents[1] / "src" / "widgets"
NODE = """const fs = require('fs'); global.window = { LAB_WIDGETS: {} };
for (const f of ['bringup_lib', 'bringup_oven']) eval(fs.readFileSync(process.argv[2] + '/' + f + '.js', 'utf8').split(process.argv[3]).join(process.argv[4]));
const B = window.BRINGUP, O = window.LAB_WIDGETS.bringup_oven.model, ask = JSON.parse(fs.readFileSync(0, 'utf8'));
B.use(ask.models);
const boards = {}; for (const n in ask.boards) boards[n] = new B.Board(ask.boards[n]);
const big = x => x === null ? 1e9 : x;
function measure(q) {
  const t = new B.Bench(boards[q.name], q.fault), out = [];
  for (const [r, b] of q.off) out.push(big(t.ohm(r, b)), big(t.diode(r, b)));
  t.on(); out.push(t.amps());
  for (const p of q.on) out.push(t.volt(p));
  if (q.name === 'count4') { for (let k = 0; k < 6; k++) t.press('SW1').press('SW1', false); out.push(t.amps(), t.count); }
  else { out.push(...t.swing('U1.35')); const u = new B.Bench(boards[q.name], q.fault, { usb: true, flash: true }).on(); out.push(u.amps(), +u.seen(), +u.flash_id(), +u.done, u.volt('U1.7')); t.press('SW6'); }
  for (const p of q.on) out.push(t.volt(p));
  return out.concat(q.leds.map(d => t.lit(d)));
}
console.log(JSON.stringify({ bench: ask.bench.map(measure),
  oven: ask.oven.map(([r, way, copper, lead]) => { const g = O.bake(ask.furnace, r, way, copper), j = O.judge(ask.furnace, g.rows, lead); return [...j.map(x => x.slice(1, 5)).flat(), ...g.rows.filter((_, k) => k % 40 === 0).map(x => x[2]).flat()]; }),
  said: ask.oven.map(([r, way, copper, lead]) => O.judge(ask.furnace, O.bake(ask.furnace, r, way, copper).rows, lead).map(x => x[5]).join('/')) }));
"""


def node(ask, old="\0", new=""):
    """old → new：先把部件的源代码改坏一处，确认这个对照抓得住。"""
    script = HERE / "build" / "widget_check.js"
    script.parent.mkdir(exist_ok=True)
    script.write_text(NODE, encoding="utf-8")
    r = subprocess.run(["node", str(script), str(WIDGETS), old if old != "\0" else "没有这句话", new], input=json.dumps(ask), stdout=subprocess.PIPE, universal_newlines=True)
    if r.returncode:
        sys.exit("node 出错")
    return json.loads(r.stdout)


def measure(b, q):
    big = lambda x: 1e9 if x is None else x                                  # noqa: E731
    t, out = Bench(b, q["fault"]), []
    for r, k in q["off"]:
        out += [big(t.ohm(r, k)), big(t.diode(r, k))]
    t.on()
    out.append(t.amps())
    out += [t.volt(p) for p in q["on"]]
    if q["name"] == "count4":
        for _ in range(6):
            t.press("SW1").release("SW1")
        out += [t.amps(), t.count]
    else:
        out += t.swing("U1.35")
        u = Bench(b, q["fault"], usb=True, flash=True).on()
        out += [u.amps(), int(u.seen()), int(u.flash_id()), int(u.done), u.volt("U1.7")]
        t.press("SW6")
    return out + [t.volt(p) for p in q["on"]] + [t.lit(d) for d in q["leds"]]


def far(a, b):
    """两串数最多差多少。1 mV、1 µA 以内的当作 0；长短不一，或者算出来不是数，算差得很远。"""
    if len(a) != len(b) or None in a:
        return 9e9
    return max(abs(x - y) / max(1.0, abs(y)) for x, y in zip(a, b))


def main():
    if not shutil.which("node") or not (WIDGETS / "bringup_lib.js").exists():
        print("SKIP  没有 Node.js，部件里的算法没有和 Python 对")
        return 0
    rnd, bench, want = random.Random(5), [], {"bench": [], "oven": []}
    for name, count in (("count4", 40), ("g1", 24)):
        b = board.load(name)
        every, pins = faults.everything(b), [f"{r}.{n}" for r, p in b.parts.items() if p.kind != "H" for n in p.pins]
        for f in [{}, *rnd.sample(every, count)]:
            fault = {k: v for k, v in f.items() if k not in ("part", "eye", "say")}
            some = [p for p in rnd.sample(pins, 14) if p.split(".")[0] not in fault.get("gone", ())]
            bench.append({"name": name, "fault": fault, "off": [rnd.sample(some, 2), ["+3V3", "GND"]], "on": some, "leds": ["D1", "D2", "D3"]})
            want["bench"].append(measure(b, bench[-1]))
    furnace = [[r, way, copper, lead] for (way, lead), r in oven.RECIPES.items() for copper in (1, 0.3)] + [
        [{"up": rnd.uniform(0.5, 4), "from": 150.0, "to": 190.0, "soak": float(rnd.randrange(0, 180, 5)), "peak": rnd.uniform(200, 290), "hold": float(rnd.randrange(0, 150, 5)), "down": 2.0}, rnd.choice(list(oven.WAYS)), 1, 0] for _ in range(6)]
    b, said, full = board.load("g1"), [], oven.COPPER
    ask = {"models": webdata.models(), "furnace": webdata.furnace(), "bench": bench, "oven": furnace, "boards": {}}
    for name in ("count4", "g1"):
        ask["boards"][name] = {k: v for k, v in webdata.one(name).items() if k != "svg"}
    for r, way, copper, lead in furnace:
        oven.COPPER = full * copper
        oven.SHEET, oven.ACROSS = 1.6 * 2.0 + oven.COPPER * 3.45, oven.COPPER * 1e-3 * 390 + 1.6e-3 * 0.8
        rows = oven.bake(b, oven.curve(r), way)
        got = oven.judge(rows, oven.PASTE[lead])
        want["oven"].append([v for g in got for v in g[1:5]] + [v for x in rows[::40] for v in x[2]])
        said.append("/".join(g[5] for g in got))
    bad = 0
    got = node(ask)
    for k, name, good in (("bench", "测试台", 1e-3), ("oven", "炉子", 1e-6)):
        miss = max(far(a, c) for a, c in zip(got[k], want[k]))
        ok = miss < good and len(got[k]) == len(want[k])
        bad += not ok
        print(f"{'ok   ' if ok else 'FAIL '} 部件的{name}：{len(want[k])} 组，一共 {sum(map(len, want[k]))} 个数，和 Python 最多差 {miss:.0e}")
    ok = got["said"] == said
    bad += not ok
    print(f"{'ok   ' if ok else 'FAIL '} 炉子合不合格的说法，{len(said)} 组{'都一样' if ok else '不一样'}")
    for k, name, old, new in (("bench", "测试台", "if (b.both.indexOf(n) >= 0) put(", "if (0) put("), ("oven", "炉子", "flow[k] -= q", "flow[k] -= 0 * q")):
        less = {**ask, "bench": ask["bench"][:30], "oven": ask["oven"][:3]}
        if k == "oven":
            old, new = "q = across * (T[k + 1] - x);", "q = 0;"
        miss = max(far(a, c) for a, c in zip(node(less, old, new)[k], want[k]))
        caught = miss > 1e-2
        bad += not caught
        print(f"{'ok   ' if caught else 'FAIL '} 故意改坏{name}，{'被抓住了' if caught else '没有被发现'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

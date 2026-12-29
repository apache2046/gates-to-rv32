"""时钟早到晚到一点，setup 和 hold 各差多少，要补多少单元。书里那个小部件用的就是这套算法。

    python3 skew.py                          三种排法比一比：同时到、手工排的、只看一个 corner 找出来的
    python3 skew.py 0.51 0.63 …              自己给七个到达时间（ns，按 data/skew.json 里 order 的次序）
    python3 skew.py widget                   网页上那个部件算得和这里一样吗（要 Node）
    python3 skew.py export 名字               从 build/flow/名字 重新量一遍（要 LibreLane）

模型故意粗：每一组触发器只有一个到达时间，加上组内的差别；ss 下的先后是 ff 下的 2.75 倍（量出来的）。
用处是比较两种排法，不是代替时序工具：手工的那一种，它说要补 282 个，真的补了 255 个。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data" / "skew.json"
HOLD = [(0.052, 3), (0.105, 6), (0.135, 7), (0.34, 8), (9, 16)]                             # ff 下能拖多少 ns，占几格：和 hand.py 里那张表一样
T, K, SETUP, GUARD, KEEP, SITE = 20.0, 2.75, 0.40, 0.22, 0.10, 1.2512                       # 周期；ss 比 ff 慢几倍；不确定度加建立时间；不确定度减保持时间；hold 留多少；一格多少 µm²


def judge(d: dict, s: dict[str, float]) -> dict:
    """s：每一组的时钟在 ff 下几时到，ns。"""
    slack = [(T + K * (s[b] - s[a]) - v - SETUP, a, b) for k, v in d["max"].items() for a, b in [k.split(">")]]
    slack += [(v + K * (s[b] - d["at"][b] if a == "in" else d["at"][a] - s[a]), a, b) for k, v in d["io"].items() for a, b in [k.split(">")]]
    cells, sites, by = 0, 0, {}
    for k, l in d["min"].items():
        a, b = k.split(">")
        for v in l:
            x = s[a] - s[b] + v - GUARD - d["half"][a] - d["half"][b]
            if x < KEEP:
                cells += 1
                sites += next(n for lim, n in HOLD if KEEP - x <= lim)
                by[k] = by.get(k, 0) + 1
    w = min(slack)
    return {"setup": w[0], "worst": w[1:], "cells": cells, "area": sites * SITE, "by": by, "strobe": d["strobe"] + s["memwb"] - d["at"]["memwb"]}


def show(d: dict, name: str, s: dict[str, float]) -> None:
    r = judge(d, s)
    print(f"{name}\n    到达 " + "  ".join(f"{d['name'][g]} {s[g]:.2f}" for g in d["order"]))
    print(f"    setup 最少剩 {r['setup']:+.2f} ns（{d['name'][r['worst'][0]]} → {d['name'][r['worst'][1]]}），补 {r['cells']} 个单元，{r['area']:,.0f} µm²，写脉冲 {r['strobe']:+.2f} ns")


def export(name: str) -> None:
    """从一次摆放里量出来：每两组之间最长的路（ss）、每个终点最短的路（ff），都不算时钟。"""
    sys.path[:0] = [str(HERE), str(ROOT / "asic/hand/lib")]
    import cellnet as C
    import flow as F
    m = C.read(F.OUT / name / "placed.v", "rv32_top")
    who = {"u_pc_en": "pc", "u_ifid": "ifid", "ifid_v": "idex", "idex_v": "exmem", "exmem_v": "memwb", "csr": "csr", "free": "valid"}
    of = {c["connections"][q][0]: i for i, c in m["cells"].items() for q in ("GCLK", "X") if i.startswith("ck_") and q in c["connections"]}
    leaf = {i: of[c["connections"]["CLK"][0]] for i, c in m["cells"].items() if "__dfxtp" in c["type"]}
    group = {i: next(v for k, v in who.items() if k in x) for i, x in leaf.items()}
    first: dict[str, str] = {}
    for i, x in sorted(leaf.items()):
        first.setdefault(x, i)
    order = ["pc", "ifid", "idex", "exmem", "memwb", "csr", "valid"]
    t = [F.WORST] + [f'puts "L {x} {c}"\nreport_checks -path_delay {w} -corner {c} -from [get_pins {i}/CLK] -format full_clock_expanded' for x, i in first.items() for c, w in (("ss", "max"), ("ff", "min"))]
    t += ['puts "L end end"', 'proc ends {p} { set x [get_property $p points]; return "[get_full_name [get_property [lindex $x 0] pin]] [get_property [lindex $x end] arrival]" }']
    for g in order:
        t.append(f"set ck_{g} {{}}; set d_{g} {{}}; foreach i {{{' '.join(i for i in group if group[i] == g)}}} {{ lappend ck_{g} [get_pins $i/CLK]; lappend d_{g} [get_pins $i/D] }}")
    for a in order:
        for b in order:
            t += [f'foreach p [find_timing_paths -from $ck_{a} -to $d_{b} -path_delay {w} -corner {c} -group_path_count {n} -endpoint_path_count 1] {{ puts "{k} {a} {b} [ends $p]" }}' for k, w, c, n in (("X", "max", "ss", 1), ("N", "min", "ff", 3000))]
    for g in order:
        t += [f'puts "IO in {g} [worst -from [all_inputs -no_clocks] -to $d_{g} -path_delay max -corner ss]"', f'puts "IO {g} out [worst -from $ck_{g} -to [all_outputs] -path_delay max -corner ss]"']
    t += ['puts "IO memwb strobe [worst -to [get_pins {u_core.u_regs.rf.n_w*/A1 u_core.u_regs.rf.q_w*/A1}] -path_delay min -corner ff]"']
    text = F.ask(name, *t)
    at: dict = {}
    for x, c, y in re.findall(r"^L (\S+) (\S+)\n(.*?)(?=^L )", text, re.M | re.S):
        q = re.search(r"^\s*\S+\s+([\d.]+) \^ " + re.escape(first[x]) + "/CLK", y, re.M) if x in first else None
        if q:
            at[x, c] = float(q[1]) % 20
    late = lambda p, c: at[leaf[p.replace("\\", "").rsplit("/", 1)[0]], c]
    mx = {f"{a}>{b}": round((float(v) - late(p, "ss")) % 20, 3) for a, b, p, v in re.findall(r"^X (\S+) (\S+) (\S+) (\S+)$", text, re.M)}
    mn: dict[str, list] = {}
    for a, b, p, v in re.findall(r"^N (\S+) (\S+) (\S+) (\S+)$", text, re.M):
        y = round((float(v) - late(p, "ff")) % 20, 2)
        if y < 1.4:                                            # 再长的，时钟怎样挪都不会出事
            mn.setdefault(f"{a}>{b}", []).append(y)
    io = {f"{a}>{b}": round(float(v), 3) for a, b, v in re.findall(r"^IO (\S+) (\S+) (\S+)$", text, re.M) if abs(float(v)) < 1e3}
    span = {g: [f(at[x, "ff"] for i, x in leaf.items() if group[i] == g) for f in (min, max)] for g in order}
    d = {"from": name, "order": order, "name": {"pc": "PC", "ifid": "IF/ID", "idex": "ID/EX", "exmem": "EX/MEM", "memwb": "MEM/WB", "csr": "CSR", "valid": "有效位", "in": "输入引脚", "out": "输出引脚"},
         "count": {g: sum(v == g for v in group.values()) for g in order}, "at": {g: round(sum(v) / 2, 3) for g, v in span.items()}, "half": {g: round((v[1] - v[0]) / 2, 3) for g, v in span.items()},
         "strobe": io.pop("memwb>strobe"), "io": io, "max": mx, "min": {k: sorted(v) for k, v in mn.items()}}
    DATA.parent.mkdir(exist_ok=True)
    DATA.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{DATA.relative_to(HERE)}：{DATA.stat().st_size:,} 字节")


def widget(d: dict) -> int:
    """部件的 JavaScript 和这里的 Python，同样的 200 种到达时间各算一遍。"""
    import random
    import shutil
    import subprocess
    if not shutil.which("node"):
        print("没有 Node，跳过")
        return 0
    r = random.Random(1)
    cases = [{g: round(r.uniform(0.35, 1.1), 2) for g in d["order"]} for _ in range(200)]
    code = ("global.window={LAB_WIDGETS:{}};global.LAB={};require(process.argv[1]);const [d,cs]=JSON.parse(require('fs').readFileSync(0,'utf8'));"
            "const j=window.LAB_WIDGETS.handsoc_skew.judge;console.log(JSON.stringify(cs.map(s=>{const q=j(d,s);return [q.setup,q.cells,q.area,q.strobe]})))")
    q = subprocess.run(["node", "-e", code, str(ROOT / "src/widgets/handsoc_skew.js")], input=json.dumps([d, cases]), capture_output=True, text=True)
    if q.returncode:
        print("FAIL  部件跑不起来：" + q.stderr[-400:])
        return 1
    want = [[(x := judge(d, s))["setup"], x["cells"], x["area"], x["strobe"]] for s in cases]
    ok = all(abs(a - b) < 1e-6 for u, v in zip(json.loads(q.stdout), want) for a, b in zip(u, v))
    print(f"{'PASS' if ok else 'FAIL'}  200 种随机的到达时间，部件和这里算的{'都一样' if ok else '不一样'}")
    return int(not ok)


def main(a: list[str]) -> int:
    if a[:1] == ["export"]:
        export(a[1])
        a = []
    if a[:1] in (["-h"], ["--help"]):
        print(__doc__)
        return 0
    d = json.loads(DATA.read_text(encoding="utf-8"))
    if a == ["widget"]:
        return widget(d)
    if a:
        show(d, "你给的", dict(zip(d["order"], map(float, a))))
        return 0
    show(d, "同时到", dict.fromkeys(d["order"], 0.55))
    show(d, "手工排的", d["at"])
    import random
    best: tuple | None = None
    for seed in range(3):                                      # 只看这个模型，找最省的
        r, s = random.Random(seed), dict(d["at"])
        cost = lambda s: (lambda q: q["area"] + 600 * max(0, 2.3 - q["setup"]) + 8000 * max(0, 0.08 - q["strobe"]))(judge(d, s))
        c = cost(s)
        for _ in range(1500):
            g = r.choice(d["order"])
            t = {**s, g: min(0.95, max(0.42, s[g] + r.gauss(0, 0.08)))}
            q = cost(t)
            if q <= c:
                s, c = t, q
        best = min(best, (c, s), key=lambda x: x[0]) if best else (c, s)
    show(d, "这个模型里最省的（真的做出来反而更差，见正文）", best[1])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

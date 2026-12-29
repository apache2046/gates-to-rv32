#!/usr/bin/env python3
"""逻辑努力：从延迟表里算出每种单元的 g 和 p，再用它们给一条路径定大小。

    python3 effort.py table               常用单元的 g 和 p，两种量法（make effort）
    python3 effort.py spice               inv_1、nand2_1、nor2_1 用 ngspice 再量一遍，和查表得到的对照（make effort-spice）
    python3 effort.py path                一条四级的路径：按逻辑努力定大小 / 全部试一遍 / 交给 ABC（make path）
    python3 effort.py stages              同样的负载，分成几级最快（make stages）
    加 --json 给画图的脚本用

一个门的延迟写成  d = τ × (g × h + p)
    h   电气努力：输出推的电容 ÷ 这个输入脚自己的电容
    g   逻辑努力：做同样大的事，这个门的输入比反相器重几倍。反相器的 g 规定为 1
    p   寄生延迟：一点负载也不带，自己也要花的时间
    τ   反相器推一个和自己一样的反相器时，正比于负载的那一份时间
做法：负载取自己输入电容的 1 倍和 6 倍，两头各查一次表，连成直线。上升、下降取平均。输入的边沿有两种给法：
    chain   一串同样的门，每级都带 h 倍的负载，边沿就用前一级送来的那个（一级一级算到不再变）。课本上的 g、p 是这样定义的，定大小、定级数都用它
    fixed   不管负载多大，输入边沿总是 50 ps。τ 偏小、p 偏大：负载变重时边沿也会变缓，这一份时间它没有算进斜率
"""
from __future__ import annotations

import itertools
import json
import math
import re
import subprocess
import sys

from lib import B, arcs, inputs, load, look, outputs, pdks, sites
from mini import Mini

SLEW = 0.05
SHOW = ["inv_1", "inv_2", "inv_4", "nand2_1", "nand2_2", "nand3_1", "nand4_1", "nor2_1", "nor2_2", "nor3_1", "nor4_1", "a21oi_1", "o21ai_1", "a22oi_1", "a211oi_1", "a222oi_1", "xor2_1", "xnor2_1", "buf_1", "and2_1", "or4_1", "mux2_1", "maj3_1"]


def stage(c: dict, a: str, y: str, sr: float, sf: float, out: float) -> dict:
    """走一级：输入上升、下降的边沿是 sr、sf，带 out（pF）。返回 rise fall trise tfall（ns）；规矩和 mini.py 一样。"""
    r: dict = {}
    for k in arcs(c, a, y):
        for e, d, t in (("rise", "cell_rise", "rise_transition"), ("fall", "cell_fall", "fall_transition")):
            up = {"positive_unate": e == "rise", "negative_unate": e == "fall"}.get(k["sense"])
            for q in (sr, sf) if up is None else (sr if up else sf,):
                if k.get(d):
                    r[e], r["t" + e] = max(r.get(e, 0.0), look(k[d], q, out)), max(r.get("t" + e, 0.0), look(k[t], q, out))
    return r


def settled(c: dict, a: str, y: str, h: float) -> dict:
    """一串同样的门，每级带 h 倍自己的输入电容：边沿传几级就不再变，取那时的一级。"""
    r = {"trise": SLEW, "tfall": SLEW}
    for _ in range(60):
        r = stage(c, a, y, r["trise"], r["tfall"], h * c["pins"][a]["cap"])
    return r


def line(c: dict, a: str, y: str, how: str = "chain") -> dict:
    """延迟拟合成直线：{"r": h 每多 1 要多少 ps, "d0": 不带负载时多少 ps}，上升和下降各一份，再加平均。"""
    d1, d2 = (settled(c, a, y, h) if how == "chain" else stage(c, a, y, SLEW, SLEW, h * c["pins"][a]["cap"]) for h in (1, 6))
    out = {}
    for e in ("rise", "fall"):
        r = 1000 * (d2[e] - d1[e]) / 5
        out[e] = {"r": r, "d0": 1000 * d1[e] - r}
    out["mean"] = {k: (out["rise"][k] + out["fall"][k]) / 2 for k in ("r", "d0")}
    return out


def tau(L: dict, how: str = "chain") -> float:
    return line(L["inv_1"], "A", "Y", how)["mean"]["r"]


def gp(L: dict, name: str, a: str | None = None, y: str | None = None, how: str = "chain") -> dict:
    c, t = L[name], tau(L, how)
    a, y = a or inputs(c)[0], y or outputs(c)[0]
    m = line(c, a, y, how)
    return {"cell": name, "pin": a, "sites": sites(c), "cin": 1000 * c["pins"][a]["cap"], "g": m["mean"]["r"] / t, "p": m["mean"]["d0"] / t,
            "g_rise": m["rise"]["r"] / t, "g_fall": m["fall"]["r"] / t, "p_rise": m["rise"]["d0"] / t, "p_fall": m["fall"]["d0"] / t}


def table(L: dict) -> list[dict]:
    """每个单元取最快和最慢的输入；同一个输入再按固定边沿量一遍。"""
    out = []
    for n in SHOW:
        q = [gp(L, n, a) for a in inputs(L[n])]
        q.sort(key=lambda r: r["p"] + 4 * r["g"])
        out.append({**q[0], "slow": q[-1], "fixed": gp(L, n, q[0]["pin"], how="fixed")})
    return out


# ───────────────────────── 一条路径 ─────────────────────────
# 每级：功能、信号走哪个引脚、输出分给几条一样的支路。第一级是外面给的驱动，固定用 inv_1，不许改
PATH = [("inv", "A", 1), ("nand3", "A", 2), ("nor2", "B", 1), ("nand2", "A", 1), ("inv", "A", 1)]
LOAD = 150.0


def sizes(L: dict, base: str) -> list[int]:
    return sorted(c["drive"] for c in L.values() if c["base"] == base and c["drive"])


def text(path, drives) -> str:
    """路径写成 mini.py 的一行，支路全都画出来。别的输入接“不挡路”的电平：与非门的接 1，或非门的接 0。"""
    out = []

    def grow(k, w, tag):
        if k == len(path):
            return
        base, pin, many = path[k]
        args = ["0" if base.startswith("nor") else "1"] * {"inv": 1, "nand2": 2, "nor2": 2, "nand3": 3, "nor3": 3}[base]
        args["ABC".index(pin)] = w
        y = f"w{k}{tag}" if k < len(path) - 1 else f"y{tag}"
        out.append((k, f"{y} = {base}_{drives[k]}({', '.join(args)})"))
        for j in range(many):
            grow(k + 1, y, tag + ("abcd"[j] if many > 1 else ""))
    grow(0, "a", "")
    return "; ".join(t for _, t in sorted(out, key=lambda x: x[0]))


def measure(path, drives, L, out_load=LOAD) -> dict:
    m = Mini(text(path, drives), L)
    at = m.run(only="a", out_load=out_load)
    y, names, tag = m.outs[0], [], ""
    for k, (_, _, many) in enumerate(path):              # 一条支路上从头到尾的几根线，两种边沿平均的到达时间
        names.append(f"w{k}{tag}" if k < len(path) - 1 else y)
        tag += "a" if many > 1 else ""
    slow = 1000 * max((v[1] for w in names[:-1] for v in at[w]), default=0.0)
    when = [0.0, *(500 * (at[w][0][0] + at[w][1][0]) for w in names)]
    return {"drives": list(drives), "slew": slow, "stage": [b - a for a, b in zip(when, when[1:])], "area": m.area(), "ps": 1000 * max(v[0] for v in at[y]), "rise": 1000 * at[y][0][0], "fall": 1000 * at[y][1][0], "mean": 500 * (at[y][0][0] + at[y][1][0])}


def by_effort(path, L, out_load=LOAD, how: str = "chain") -> dict:
    """按逻辑努力从后往前定大小。第一级已经定死。"""
    q = [gp(L, f"{b}_1", p, how=how) for b, p, _ in path]
    G, B_, H = math.prod(r["g"] for r in q), math.prod(m for _, _, m in path), out_load / q[0]["cin"]
    f = (G * B_ * H) ** (1 / len(path))
    want, c = [0.0] * len(path), out_load
    for k in range(len(path) - 1, -1, -1):               # 这一级该有的输入电容 = g × 它推的全部电容 ÷ f
        want[k] = c = q[k]["g"] * path[k][2] * c / f
    pick = [1] + [min(sizes(L, path[k][0]), key=lambda d: abs(math.log(L[f"{path[k][0]}_{d}"]["pins"][path[k][1]]["cap"] * 1000 / want[k]))) for k in range(1, len(path))]
    return {"G": G, "B": B_, "H": H, "F": G * B_ * H, "f": f, "want": want, "p": sum(r["p"] for r in q), "ps": tau(L, how) * (len(path) * f + sum(r["p"] for r in q)), "drives": pick, "gp": q}


def exhaustive(path, L, out_load=LOAD) -> list[dict]:
    return [measure(path, [1, *d], L, out_load) for d in itertools.product(*[sizes(L, b) for b, _, _ in path[1:]])]


def by_abc(path, L, out_load=LOAD) -> dict:
    """同一条路径，全部从 1 号开始，让 ABC 自己放大、缩小。驱动 inv_1 用 set_driving_cell 告诉它，里面带好几级的 bufinv 不许用。"""
    from env import tool_env
    P, lib = "sky130_fd_sc_hd__", pdks.corner_file(pdks.get("sky130"), "tt")
    m, ins, body = Mini(text(path, [1] * len(path)), L), [], []
    first = m.cells[0][1][0]                             # 驱动的输出就是这个模块的输入
    for i, (c, ys, xs) in enumerate(m.cells[1:]):
        pins = []
        for p, x in zip(inputs(c), xs):
            if x in "01":
                x = f"k{i}{p}"
                ins.append(x)
            pins.append(f".{p}({x})")
        body.append(f"  {P}{c['short']} u{i} ({', '.join(pins)}, .{outputs(c)[0]}({ys[0]}));")
    wires = [ys[0] for _, ys, _ in m.cells[1:] if ys[0] not in m.outs]
    v, s, o = B / "path.v", B / "path.abc", B / "path_abc.v"
    B.mkdir(exist_ok=True)
    v.write_text(f"module path ({', '.join([first, *ins, *m.outs])});\n  input {', '.join([first, *ins])};\n  output {', '.join(m.outs)};\n  wire {', '.join(wires)};\n" + "\n".join(body) + "\nendmodule\n", encoding="utf-8")
    (B / "path.constr").write_text(f"set_driving_cell {P}inv_1\nset_load {out_load}\n", encoding="utf-8")
    s.write_text(f"read_lib -X {P}bufinv_8 -X {P}bufinv_16 -X {P}lpflow* -X {P}clk* -w {lib}\nread_verilog -m {v}\nread_constr {B / 'path.constr'}\ntopo\nupsize\ndnsize\nstime -p\nwrite_verilog {o}\n", encoding="utf-8")
    o.unlink(missing_ok=True)
    r = subprocess.run(["yosys-abc", "-f", str(s)], env=tool_env(), capture_output=True, text=True, stdin=subprocess.DEVNULL)
    t, d, at = o.read_text(encoding="utf-8") if o.exists() else "", {}, m.outs[0]
    cells = {re.search(r"\.[XY]\((\w+)\)", c)[1]: (b, int(n), c) for b, n, c in re.findall(rf"{P}(\w+?)_(\d+)\s+\w+\((.*?)\);", t, re.S)}
    for base, pin, _ in reversed(path[1:]):              # 从一个输出往回走，一级一级认
        if at not in cells or cells[at][0] != base:
            sys.exit("没有读懂 ABC 的结果：\n" + (r.stdout + r.stderr)[-1200:])
        d[base, pin, len(d)] = cells[at][1]
        at = re.search(rf"\.{pin}\((\w+)\)", cells[at][2])[1]
    return measure(path, [1, *reversed(list(d.values()))], L, out_load)


def show_path(L) -> dict:
    e = by_effort(PATH, L)
    every = exhaustive(PATH, L)
    best = min(every, key=lambda r: r["ps"])
    ones = measure(PATH, [1] * len(PATH), L)
    mine = measure(PATH, e["drives"], L)
    near = [r for r in every if r["ps"] <= 1.03 * best["ps"]]
    lean = min(near, key=lambda r: (r["area"], r["ps"]))
    abc = by_abc(PATH, L)
    return {"path": PATH, "load": LOAD, "effort": e, "fixed": by_effort(PATH, L, how="fixed"), "ones": ones, "mine": mine, "best": best, "lean": lean, "abc": abc, "all": every, "max": measure(PATH, [1] + [max(sizes(L, b)) for b, _, _ in PATH[1:]], L)}


def best_effort(p: float) -> float:
    """一串反相器总共放大 F 倍，级数 n = ln F ÷ ln f，总延迟正比于 (f + p) ÷ ln f。它最小时 f·(ln f − 1) = p。"""
    lo, hi = 2.0, 50.0
    for _ in range(60):
        f = (lo + hi) / 2
        lo, hi = (f, hi) if f * (math.log(f) - 1) < p else (lo, f)
    return lo


def stages(L, out_load=300.0) -> list[dict]:
    """一个 inv_1 推 out_load：在后面再加 0 到 6 只反相器，每种级数都把大小全部试一遍。"""
    out = []
    g1, g0 = gp(L, "inv_1"), gp(L, "inv_1", how="fixed")
    F = out_load / g1["cin"]
    size = [d for d in sizes(L, "inv")]
    for n in range(1, 7):
        path = [("inv", "A", 1)] * n
        # 大小只试不减小的，不然 7 的 5 次方太多
        best = min((measure(path, [1, *d], L, out_load) for d in itertools.combinations_with_replacement(size, n - 1)), key=lambda r: r["ps"])
        out.append({**best, "n": n, "model": tau(L) * (n * F ** (1 / n) + n * g1["p"]), "fixed": tau(L, "fixed") * (n * F ** (1 / n) + n * g0["p"]), "f": F ** (1 / n)})
    return out


def chain_spice(name: str, pin: str, cin: float, h: float) -> float:
    """ngspice：九级同样的门接成一串，每根线再补电容，凑成 h 倍的负载。返回中间几级平均每级多少 ps（两级正好一次上升、一次下降）。"""
    import sim
    text, pins = sim.subckt(name, "pex")
    side = sim.side_values(name, pin, "Y")[0]
    std = {"VNB": "0", "VPB": "vdd", "VPWR": "vdd", "VGND": "0", **{p: "vdd" if v else "0" for p, v in side.items() if p != "inverting"}}
    body = [f"x{i} {' '.join({**std, pin: f'n{i}', 'Y': f'n{i + 1}'}[p] for p in pins)} sky130_fd_sc_hd__{name}\nc{i} n{i + 1} 0 {1000 * cin * (h - (i < 8)):.5f}f" for i in range(9)]
    ctl = ["tran 0.5p 9n", *(f"meas tran {v} trig v(n{a}) val=0.9 rise=1 targ v(n{a + 2}) val=0.9 rise=1" for v, a in (("a", 4), ("b", 5))), 'echo "ROW $&a $&b"']
    deck = "\n".join([f"* {name}", '.include "../../.tools/pdk/sky130_spice/models_tt.spice"', text, ".temp 25", "vdd vdd 0 1.8", "vin n0 0 pulse(0 1.8 0.1n 0.08n 0.08n 4.4n 9n)", *body, ".control", *ctl, ".endc", ".end", ""])
    return 1e12 * sum(sim.run(deck, f"chain_{name}_{h:g}").rows("ROW")[0]) / 4


def spice(L) -> list[dict]:
    import sim
    out, ref = [], {}
    for name, pin in (("inv_1", "A"), ("nand2_1", "A"), ("nor2_1", "B")):
        cin, row = L[name]["pins"][pin]["cap"], {"cell": name, "pin": pin}
        pts = sim.arc(name, pin, "Y", sim.side_values(name, pin, "Y")[0], [(SLEW, cin), (SLEW, 6 * cin)], "pex")
        for how, (d1, d6) in (("fixed", [500 * (q["rise"] + q["fall"]) for q in pts]), ("chain", [chain_spice(name, pin, cin, h) for h in (1, 6)])):
            r = (d6 - d1) / 5
            t = ref.setdefault(how, r)
            q = gp(L, name, pin, how=how)
            row[how] = {"tau": t, "g": r / t, "p": (d1 - r) / t, "lib_g": q["g"], "lib_p": q["p"], "lib_tau": tau(L, how)}
        out.append(row)
    return out


def main(argv: list[str]) -> int:
    L = load()
    mode = next((a for a in argv if not a.startswith("-")), "table")
    js = "--json" in argv
    if mode == "table":
        rows = table(L)
        if js:
            print(json.dumps({"tau": tau(L), "rows": rows}))
            return 0
        print(f"边沿由前一级送来：τ = {tau(L):.1f} ps。输入边沿固定 50 ps：τ = {tau(L, 'fixed'):.1f} ps")
        print("                          前一级送来的边沿            固定 50 ps    最慢的脚，前一级送来")
        print("  单元       格 输入 fF  脚    g     p   升 / 降的 g     g     p      脚    g     p")
        for r in rows:
            w, x = r["slow"], r["fixed"]
            print(f"  {r['cell']:<10}{r['sites']:>3}{r['cin']:>7.2f}   {r['pin']:<3}{r['g']:>5.2f}{r['p']:>6.1f}   {r['g_rise']:.2f} / {r['g_fall']:.2f}{x['g']:>8.2f}{x['p']:>6.1f}" + (f"     {w['pin']:<3}{w['g']:>5.2f}{w['p']:>6.1f}" if w["pin"] != r["pin"] else ""))
    elif mode == "spice":
        rows = spice(L)
        if js:
            print(json.dumps(rows))
            return 0
        for how, zh in (("fixed", "输入边沿固定 50 ps"), ("chain", "九级同样的门，边沿由前一级送来")):
            print(f"{zh}　　τ：仿真 {rows[0][how]['tau']:.1f} ps，查表 {rows[0][how]['lib_tau']:.1f} ps")
            for r in rows:
                q = r[how]
                print(f"  {r['cell']:<9}{r['pin']}    g：仿真 {q['g']:.2f}，查表 {q['lib_g']:.2f}    p：仿真 {q['p']:.1f}，查表 {q['lib_p']:.1f}")
    elif mode == "path":
        d = show_path(L)
        if js:
            print(json.dumps(d))
            return 0
        e = d["effort"]
        print("路径：" + " → ".join(b + (f"，分成 {m} 条一样的支路" if m > 1 else "") for b, _, m in PATH) + f"，每条推 {LOAD:g} fF。第一级固定是 inv_1")
        print(f"G = {' × '.join(format(r['g'], '.2f') for r in e['gp'])} = {e['G']:.2f}　B = {e['B']}　H = {e['H']:.1f}　F = {e['F']:.0f}　每级 f = F^(1/{len(PATH)}) = {e['f']:.2f}")
        print("应有的输入电容（fF）：" + "　".join(f"{w:.1f}" for w in e["want"]))
        print(f"预计延迟 τ × ({len(PATH)} × {e['f']:.2f} + {e['p']:.1f}) = {e['ps']:.0f} ps（用固定 50 ps 边沿量的 g、p 来算是 {d['fixed']['ps']:.0f} ps）\n")
        print("  怎样定的                       大小            面积（格）   延迟 ps：两种边沿平均   较慢的一种")
        for n, k in (("全部 1 号", "ones"), ("除第一级外全部最大号", "max"), ("逻辑努力，取最接近的大小", "mine"), ("ABC 的 upsize、dnsize", "abc"), (f"全部试一遍，{len(d['all'])} 种里最快", "best"), ("比最快慢 3% 以内，最小的", "lean")):
            r = d[k]
            pad = 30 - sum(2 if ord(ch) > 0x2E80 else 1 for ch in n)
            print(f"  {n}{' ' * pad} {'-'.join(map(str, r['drives'])):<14}{r['area']:>6}{r['mean']:>22.0f}{r['ps']:>14.0f}")
        rank = lambda k: 1 + sum(r[k] < d["mine"][k] for r in d["all"])
        m = min(d["all"], key=lambda r: r["mean"])
        print(f"\n按平均算最快的是 {'-'.join(map(str, m['drives']))}：{m['mean']:.0f} ps。逻辑努力那一行，路径中间最缓的边沿 {d['mine']['slew']:.0f} ps")
        print(f"逻辑努力定的大小，在 {len(d['all'])} 种里按平均排第 {rank('mean')}，按较慢的一种排第 {rank('ps')}")
    elif mode == "stages":
        rows = stages(L)
        if js:
            print(json.dumps(rows))
            return 0
        print("inv_1 推 300 fF，后面再接几只反相器。每种级数都把大小试遍")
        print("                     公式，ps               全部试一遍，查表，ps")
        print("  级数  每级放大   前一级的边沿  固定 50 ps   两种边沿平均   较慢的一种   大小")
        for r in rows:
            print(f"  {r['n']:>3}{r['f']:>10.1f}{r['model']:>13.0f}{r['fixed']:>13.0f}{r['mean']:>14.0f}{r['ps']:>14.0f}       {'-'.join(map(str, r['drives']))}")
        p, q = gp(L, "inv_1")["p"], gp(L, "inv_1", how="fixed")["p"]
        print(f"级数可以随便取时，每级放大几倍最好：p = {p:.1f} 时 {best_effort(p):.1f} 倍；要是 p = {q:.1f}，就成了 {best_effort(q):.1f} 倍")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

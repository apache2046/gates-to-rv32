#!/usr/bin/env python3
"""自己给一个单元做一份 Liberty：引脚电容、三条弧的延迟和边沿、内部能量、每种状态的漏电，全部用 ngspice 量。

    python3 char.py                  量 a21oi_1，写成 build/my_a21oi_1.lib，再和工厂的逐格比（make char，约半分钟）
    python3 char.py --compare        不重新量，只比（make char-compare）
    python3 char.py --sta            同一条小路径，用工厂的 .lib 和自己的 .lib 各让 OpenSTA 算一遍（make char-sta）
    python3 char.py --json           误差，给画图的脚本用
    python3 char.py --states         B1 → Y 有三种“其余输入”，各量一遍（make char-states）

网表用代工厂的提取网表（data/pex/a21oi），表的坐标照抄工厂的 7 × 7。约定也照抄：
  延迟：几种状态里取最慢的（库文件开头写着 default_arc_mode : worst_edges）
  能量：电源给出的，减去算在负载头上的 ½·C·V²（时序工具会另外加）；几种状态里也取最大的
  工厂把一部分能量记在输入引脚自己名下（输出不动时也要花的那一份）。这里全部记在输出上，所以比的时候把工厂的两笔加起来
"""
from __future__ import annotations

import json
import subprocess
import sys

from lib import B, HERE, ROOT, delay, inputs, load, look, pdks, read

CELL = "a21oi_1"
KINDS = [("cell_rise", "rise", "上升延迟"), ("cell_fall", "fall", "下降延迟"), ("rise_transition", "trise", "上升的边沿"), ("fall_transition", "tfall", "下降的边沿")]
MINE = B / f"my_{CELL}.lib"


def measure() -> dict:
    """{"cap": {引脚: (平均, 上升, 下降)}, "arcs": {引脚: {表名: 7 × 7}}, "leak": [(状态, nW)], "x": …, "y": …}"""
    import sim
    ref = load()[CELL]
    t = next(a for a in ref["arcs"] if a["from"] == "A1")["cell_rise"]
    xs, ys = t["x"], t["y"]
    points = [(s, c) for s in xs for c in ys]
    out: dict = {"x": xs, "y": ys, "cap": {}, "arcs": {}, "leak": [], "states": {}}
    for pin in inputs(ref):
        sides = sim.side_values(CELL, pin, "Y")
        runs = [sim.arc(CELL, pin, "Y", s, points, "pex") for s in sides]
        grid = lambda k, pick, rs=runs: [[pick(r[i * len(ys) + j][k] for r in rs) for j in range(len(ys))] for i in range(len(xs))]
        out["arcs"][pin] = {name: grid(k, max) for name, k, _ in KINDS}
        mean = lambda v: (lambda q: sum(q) / len(q))(list(v))
        half = [0.5 * 1000 * c * 1.8 ** 2 for c in ys]
        for name, k in (("rise_power", "erise"), ("fall_power", "efall")):
            out["arcs"][pin][name] = [[(v - half[j]) / 1000 for j, v in enumerate(row)] for row in grid(k, max)]
        q = [sim.capacitance(CELL, pin, s, "pex") for s in sides]
        out["cap"][pin] = tuple(mean(r[k] for r in q) for k in ("half", "rise", "fall"))
    states = [dict(zip(("A1", "A2", "B1"), map(int, w))) for w, _ in LEAK]
    out["leak"] = [(w, v) for (w, _), v in zip(LEAK, sim.leakage(CELL, states, "pex"))]
    return out


LEAK = [(f"{k:03b}", " & ".join(p if b == "1" else "!" + p for p, b in zip(("A1", "A2", "B1"), f"{k:03b}"))) for k in range(8)]


def write(m: dict) -> str:
    """量到的数写成 Liberty 的样子。"""
    num = lambda v: ", ".join(f"{x:.7f}" for x in v)
    idx = f'          index_1 ("{num(m["x"])}");\n          index_2 ("{num(m["y"])}");\n'
    tab = lambda name, tmpl, v: f'        {name} ({tmpl}) {{\n{idx}          values ({", ".join(chr(34) + num(r) + chr(34) for r in v)});\n        }}\n'
    out = [f'/* 由 asic/cellib/char.py 生成：{CELL}，ngspice 加公开的晶体管模型，典型角 1.80 V、25 °C */', "library (mine) {", "  delay_model : table_lookup;", '  time_unit : "1ns";', '  voltage_unit : "1V";', '  current_unit : "1mA";',
           '  leakage_power_unit : "1nW";', '  pulling_resistance_unit : "1kohm";', "  capacitive_load_unit (1.0, pf);", "  input_threshold_pct_rise : 50; input_threshold_pct_fall : 50; output_threshold_pct_rise : 50; output_threshold_pct_fall : 50;",
           "  slew_lower_threshold_pct_rise : 20; slew_lower_threshold_pct_fall : 20; slew_upper_threshold_pct_rise : 80; slew_upper_threshold_pct_fall : 80;", "  nom_voltage : 1.8; nom_temperature : 25; nom_process : 1;",
           "  lu_table_template (t) { variable_1 : input_net_transition; variable_2 : total_output_net_capacitance;\n" + f'    index_1 ("{num(m["x"])}"); index_2 ("{num(m["y"])}"); }}',
           "  power_lut_template (p) { variable_1 : input_transition_time; variable_2 : total_output_net_capacitance;\n" + f'    index_1 ("{num(m["x"])}"); index_2 ("{num(m["y"])}"); }}',
           f"  cell (sky130_fd_sc_hd__{CELL}) {{", "    area : 5.0048;"]
    out += [f'    leakage_power () {{ when : "{expr}"; value : {v:.7f}; }}' for (w, expr), (_, v) in zip(LEAK, m["leak"])]
    out.append(f"    cell_leakage_power : {sum(v for _, v in m['leak']) / 8:.7f};")
    for p, (c, r, f) in m["cap"].items():
        out.append(f"    pin ({p}) {{ direction : input; capacitance : {c / 1000:.7f}; rise_capacitance : {r / 1000:.7f}; fall_capacitance : {f / 1000:.7f}; }}")
    out.append(f'    pin (Y) {{ direction : output; max_capacitance : {m["y"][-1]}; function : "!((A1 & A2) | B1)";')
    for p, t in m["arcs"].items():
        out.append(f"      timing () {{\n        related_pin : {p}; timing_sense : negative_unate; timing_type : combinational;\n" + "".join(tab(n, "t", t[n]) for n, _, _ in KINDS) + "      }")
        out.append(f"      internal_power () {{\n        related_pin : {p};\n" + "".join(tab(n, "p", t[n]) for n in ("rise_power", "fall_power")) + "      }")
    return "\n".join(out + ["    }", "  }", "}", ""])


def errors() -> dict:
    """两份 .lib 都用同一个读法读进来，逐格相减。"""
    a, b = read(MINE, pdks.get("sky130"))[CELL], load()[CELL]
    out: dict = {"delay": {}, "cap": {}, "leak": []}
    for p in inputs(b):
        ka, kb = (next(k for k in c["arcs"] if k["from"] == p) for c in (a, b))
        for n, _, zh in KINDS:
            out["delay"][p, zh] = [100 * (x / y - 1) for r, s in zip(ka[n]["v"], kb[n]["v"]) for x, y in zip(r, s) if y > 0.02]
        out["cap"][p] = (1000 * a["pins"][p]["cap"], 1000 * b["pins"][p]["cap"])
        pa, pb = (next(k for k in c["power"] if k["from"] == p) for c in (a, b))
        own = next(q for q in b["power"] if q["pin"] == p)                  # 记在输入引脚名下的
        cyc = lambda q: [1000 * (x + y) for r, s in zip(q["rise_power"]["v"], q["fall_power"]["v"]) for x, y in zip(r, s)]
        pin = [1000 * (look(own["rise_power"], x) + look(own["fall_power"], x)) for x in pb["rise_power"]["x"]]
        total = [v + pin[i // 7] for i, v in enumerate(cyc(pb))]
        out["delay"][p, "来回一次的内部能量"] = [100 * (x / y - 1) for x, y in zip(cyc(pa), total)]
        out.setdefault("energy", {})[p] = (cyc(pa)[2 * 7 + 3], cyc(pb)[2 * 7 + 3], pin[2])
    lb = {frozenset(w.replace(" ", "").split("&")): v for w, v in b["leak"]}
    for (w, expr), (_, va) in zip(LEAK, a["leak"]):
        out["leak"].append((w, 1000 * va, 1000 * lb[frozenset(expr.replace(" ", "").split("&"))]))
    return out


def compare(js: bool) -> int:
    if not MINE.exists():
        sys.exit("还没有量过，先运行 python3 char.py")
    e = errors()
    if js:
        print(json.dumps({"delay": [[p, zh, v] for (p, zh), v in e["delay"].items()], "cap": e["cap"], "leak": e["leak"], "energy": e["energy"]}, ensure_ascii=False))
        return 0
    # 先取绝对值再平均：直接平均的话，一格 +5% 和一格 −5% 会抵消成 0
    timing = [v for (_, zh), v in e["delay"].items() if "能量" not in zh]
    size = lambda v: sum(abs(x) for x in v) / len(v)
    left = 49 * len(timing) - sum(len(v) for v in timing)
    print(f"{CELL}：自己量的比工厂的差百分之几。先取绝对值再平均 / 相差最大的一格")
    print(f"延迟和边沿一共 {49 * len(timing)} 格，工厂的数不到 20 ps 的 {left} 格不算")
    print("  输入   " + "".join(f"{zh:<12}" for _, _, zh in KINDS) + "来回一次的内部能量")
    for p in e["cap"]:
        print(f"  {p:<5}" + "".join(f"{size(v):6.1f} /{max(v, key=abs):+6.1f}    " for (q, _), v in e["delay"].items() if q == p))
    print("\n  输入电容（fF）：自己量的 / 工厂的   " + "　".join(f"{p} {a:.2f} / {b:.2f}" for p, (a, b) in e["cap"].items()))
    print("\n  来回一次的内部能量（fJ，边沿 53 ps、负载 9.1 fF）：" + "　".join(f"{p} {a:.1f} / {b:.1f}" + (f" + {c:.1f}（引脚）" if c > 0.05 else "") for p, (a, b, c) in e["energy"].items()))
    print("\n  漏电（pW）　A1 A2 B1   自己量的   工厂的")
    for w, a, b in e["leak"]:
        print(f"              {' '.join(w)}    {a:8.2f} {b:8.2f}")
    worst = max(size(v) for v in timing)
    print(f"\n{'PASS' if worst < 8 else 'FAIL'}  延迟和边沿：平均差得最多的一张表 {worst:.1f}%，差得最多的一格 {max((x for v in timing for x in v), key=abs):+.1f}%")
    return 0 if worst < 8 else 1


def states() -> int:
    import sim
    ref = load()[CELL]
    s, c = 0.0531329, 0.00912787
    r = delay(ref, "B1", "Y", s, c)
    print("a21oi_1 的 B1 → Y，输入边沿 53 ps，负载 9.1 fF")
    print("  A1 A2    上升 ps   下降 ps   来回一次从电源取 fJ")
    for q in sorted(sim.side_values(CELL, "B1", "Y"), key=lambda q: (q["A1"], q["A2"])):
        m = sim.arc(CELL, "B1", "Y", q, [(s, c)], "pex")[0]
        print(f"  {q['A1']}  {q['A2']}   {1000 * m['rise']:8.1f}  {1000 * m['fall']:8.1f}  {m['erise'] + m['efall']:12.1f}")
    print(f"  工厂的表 {1000 * r['rise']:6.1f}  {1000 * r['fall']:8.1f}")
    return 0


def sta() -> int:
    """三个 a21oi_1 首尾相接。两份库里单元同名，所以分两次运行。"""
    from env import tool_env
    B.mkdir(exist_ok=True)
    P = "sky130_fd_sc_hd__a21oi_1"
    (B / "three.v").write_text(f"module three (input a, b, c, output y);\n  wire n1, n2;\n  {P} u1 (.A1(a), .A2(b), .B1(c), .Y(n1));\n  {P} u2 (.A1(b), .A2(n1), .B1(c), .Y(n2));\n  {P} u3 (.A1(a), .A2(b), .B1(n2), .Y(y));\nendmodule\n", encoding="utf-8")
    sta_bin = ROOT / ".tools/opensta/bin/sta"
    if not sta_bin.exists():
        sys.exit("没有找到 OpenSTA：先运行 python3 tools/setup.py --sta")
    for name, lib in (("工厂的", pdks.corner_file(pdks.get("sky130"), "tt")), ("自己的", MINE)):
        t = B / "three.tcl"
        t.write_text(f"read_liberty {lib}\nread_verilog {B / 'three.v'}\nlink_design three\ncreate_clock -name c -period 10\nset_input_delay 0 -clock c [all_inputs]\nset_output_delay 0 -clock c [all_outputs]\n"
                     "set_input_transition 0.05 [all_inputs]\nset_load 0.01 [all_outputs]\nreport_checks -path_delay max -fields {slew cap} -digits 4\nexit\n", encoding="utf-8")
        r = subprocess.run([str(sta_bin), "-no_splash", "-exit", str(t)], env=tool_env(), capture_output=True, text=True, stdin=subprocess.DEVNULL)
        keep = [x for x in r.stdout.splitlines() if "(sky130" in x or "data arrival" in x]
        print(f"{name} .lib：\n" + "\n".join("  " + x.replace("sky130_fd_sc_hd__", "") for x in keep[:5]) if keep else r.stdout + r.stderr)
    return 0


def main(argv: list[str]) -> int:
    if "--states" in argv:
        return states()
    if "--sta" in argv:
        return sta()
    if "--compare" not in argv and "--json" not in argv:
        m = measure()
        B.mkdir(exist_ok=True)
        MINE.write_text(write(m), encoding="utf-8")
        print(f"写好了 {MINE.relative_to(HERE)}：{len(MINE.read_text(encoding='utf-8').splitlines())} 行")
    return compare("--json" in argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

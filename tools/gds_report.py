"""把流程留下的一大堆报告整理成几张小表。

    python3 tools/gds_report.py stages rv32 [--tag run]       一步一步看：单元、面积、线长、时序怎么变
    python3 tools/gds_report.py signoff rv32 [--tag run]      sign-off：九个 corner 的时序，面积、功耗、压降、DRC、LVS、天线
    python3 tools/gds_report.py compare rv32 t1 t2 t3         几次尝试放在一起比
    python3 tools/gds_report.py path rv32 [--corner max_ss_100C_1v60] [--hold]    最慢（或最快）的那条路径
    python3 tools/gds_report.py fmax rv32 [--tag run]         触发器到触发器最长要多久，时钟最快能到多少；
                                                              加 --synth：改用综合刚做完的网表，不算连线（没有版图时只能这样估）
    python3 tools/gds_report.py cells rv32 [--tag run]        用了哪些单元，各多少个
    python3 tools/gds_report.py clock rv32 [--tag run]        时钟树：几级、几个缓冲器，时钟最早和最晚什么时候到
    python3 tools/gds_report.py congestion rv32 [--tag run]   拥塞：global routing 之后，每一层的走线轨道用掉几成
    python3 tools/gds_report.py antenna rv32 [--tag run]      天线：每次检查时有几处超限，修的时候加了几个二极管
加 --json 输出原始数字。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import unicodedata
from fnmatch import fnmatch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gds import need_final, BUILD, hms, native_env, runtime_s, step_dirs, step_id  # noqa: E402
from setup_gds import VENV  # noqa: E402

INF = 1e30


def wide(s: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def table(head: list[str], rows: list[list[str]], left: int = 1) -> str:
    """对齐的文字表：前 left 列左对齐，其余右对齐。汉字按两格宽算。"""
    w = [max(wide(r[k]) for r in [head] + rows) for k in range(len(head))]

    def line(r: list[str]) -> str:
        return "  ".join(c + " " * (w[k] - wide(c)) if k < left else " " * (w[k] - wide(c)) + c for k, c in enumerate(r)).rstrip()
    return "\n".join([line(head), "  ".join("─" * x for x in w)] + [line(r) for r in rows])


def say(text: str, width: int = 86, indent: str = "") -> None:
    """打印一段话，太长就在标点后面折行，免得终端从字中间断开。"""
    line = ""
    for part in re.findall(r"[^，。；：、]*[，。；：、]|[^，。；：、]+$", text):
        if line and wide(indent + line + part.rstrip("，。；：、")) > width:
            print(indent + line)
            line = ""
        line += part
    if line:
        print(indent + line)


def num(v, d: int = 2, plus: bool = False) -> str:
    if v is None:
        return "—"
    v = float(v)
    if abs(v) > INF:
        return "—"
    return f"{v:{'+' if plus else ''},.{d}f}"


def load(run: Path) -> dict:
    """最后一步的累计指标。"""
    f = run / "final" / "metrics.json"
    if f.exists():
        return json.loads(f.read_text())
    ds = [d for d in step_dirs(run) if (d / "state_out.json").exists()]
    if not ds:
        sys.exit(f"{run} 里没有结果，先运行流程")
    return json.loads((ds[-1] / "state_out.json").read_text())["metrics"]


def find(run: Path, sid: str, nth: int = -1) -> Path | None:
    ds = [d for d in step_dirs(run) if step_id(d) == sid]
    return ds[nth] if ds else None


def sta(run: Path, corner: str, tcl: str, synth: bool = False, sdc: Path | None = None) -> str:
    """读入最后的网表、约束、从版图提取的电阻电容，在一个 corner 里直接问 OpenSTA；返回它打印的全部文字。

    corner 例如 max_ss_100C_1v60：第一段是连线（nom / min / max），后面是晶体管的快慢、温度、电压。
    synth：换成综合刚做完的网表，没有连线的电阻电容，时钟也当作同时到达每个触发器。
    sdc：不用那次运行最后的约束，换成这一份。"""
    fin = run / "final"
    res = json.loads((run / "resolved.json").read_text())
    libs = [f for pat, fs in res["CELL_LIBS"].items() if fnmatch(corner, pat) for f in fs]
    for m in (res.get("MACROS") or {}).values():
        libs += [f for pat, fs in (m.get("lib") or {}).items() if fnmatch(corner, pat) for f in fs]
    nl = next((find(run, "Yosys.Synthesis", 0) if synth else fin / "nl").glob("*.nl.v"))
    wires = "" if synth else f"read_spef {{{next((fin / 'spef' / corner.split('_')[0]).glob('*.spef'))}}}\nset_propagated_clock [all_clocks]"
    env = native_env(2)
    sign = res.get("SIGNOFF_SDC_FILE")                    # final/sdc 里是布局布线用的约束；签核另有一份时，用签核的
    if not sdc and sign and sign != res.get("PNR_SDC_FILE"):
        sdc = Path(sign)
    if sdc:                                               # 设计目录里的约束会引用流程的变量：照流程的办法放进环境
        env |= {k: " ".join(map(str, v)) if isinstance(v, list) else str(v) for k, v in res.items() if isinstance(v, (str, int, float, list)) and not isinstance(v, bool)}
        env["SCRIPTS_DIR"] = str(next(VENV.glob("lib/python*/site-packages/librelane/scripts")))
    script = run / "sta.tcl"
    script.write_text("".join(f"read_liberty {{{f}}}\n" for f in libs) + f"""read_verilog {{{nl}}}
link_design {nl.name.split('.')[0]}
read_sdc {{{sdc or next((fin / 'sdc').glob('*.sdc'))}}}
{wires or 'unset_propagated_clock [all_clocks]'}
{tcl}
exit
""")
    r = subprocess.run([str(VENV / "bin" / "sta"), "-exit", "-no_splash", str(script)], env=env, capture_output=True, text=True)
    if r.returncode:
        sys.exit("OpenSTA 出错：\n" + (r.stdout + r.stderr)[-2000:])
    return r.stdout + r.stderr


def arrivals(run: Path, corner: str) -> dict[str, float]:
    """让 OpenSTA 算出时钟沿到达每个触发器的时刻（纳秒）。结果存成 JSON，第二次直接读。"""
    cache = run / f"clock_arrivals_{corner}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    text = sta(run, corner, """foreach p [all_registers -clock_pins] {
    puts "ARR [get_full_name $p] [get_property $p arrival_max_rise]"
}""")
    res = {m[0].rsplit("/", 1)[0]: float(m[1]) for m in re.findall(r"^ARR (\S+) ([\d.]+)", text, re.M)}
    if not res:
        sys.exit("OpenSTA 没有给出到达时刻：\n" + text[-1500:])
    cache.write_text(json.dumps(res))
    return res


# ───────────────────────────────── 分步 ─────────────────────────────────
STAGES = [   # 步骤 ID, 第几次出现, 显示的名字
    ("Yosys.Synthesis", 0, "综合"), ("OpenROAD.Floorplan", 0, "floorplan"), ("OpenROAD.TapEndcapInsertion", 0, "放阱接触单元"),
    ("OpenROAD.GlobalPlacement", 0, "global placement"), ("OpenROAD.RepairDesignPostGPL", 0, "修扇出和边沿"), ("OpenROAD.DetailedPlacement", 0, "detailed placement"),
    ("OpenROAD.CTS", 0, "CTS"), ("OpenROAD.ResizerTimingPostCTS", 0, "修 setup 和 hold"), ("OpenROAD.GlobalRouting", 0, "global routing"),
    ("OpenROAD.RepairDesignPostGRT", 0, "routing 后再修扇出"), ("OpenROAD.RepairAntennasPostGRT", 0, "修天线"), ("OpenROAD.ResizerTimingPostGRT", 0, "routing 后再修时序"),
    ("OpenROAD.DetailedRouting", 0, "detailed routing"), ("OpenROAD.RepairAntennasPostDRT", 0, "再修天线"), ("OpenROAD.FillInsertion", 0, "放填充单元"),
    ("OpenROAD.STAPostPNR", 0, "sign-off 时序"),
]


def cmd_stages(run: Path, js: bool) -> int:
    rows, raw = [], []
    ds = step_dirs(run)
    for sid, nth, name in STAGES:
        k = [i for i, d in enumerate(ds) if step_id(d) == sid and (d / "state_out.json").exists()]
        if len(k) <= nth:
            continue
        d = ds[k[nth]]
        m = json.loads((d / "state_out.json").read_text())["metrics"]
        if sid == "Yosys.Synthesis":
            n, area = m.get("design__instance__count"), m.get("design__instance__area")
        else:
            n = m.get("design__instance__count__stdcell")
            area = m.get("design__instance__area__stdcell")
        util = m.get("design__instance__utilization")
        wl = m.get("route__wirelength") or m.get("global_route__wirelength") if "Rout" in sid or "GRT" in sid or "DRT" in sid or "Fill" in sid or "STA" in sid else (
            m.get("route__wirelength__estimated") if "Placement" in sid else None)
        # 时序：这一步之后紧接着的那次静态时序分析。碰到下一个阶段就停，不替它报数；
        # 时钟树做好以前不列：时钟还没有线可走，那时候算出来的 slack 不作数
        t = {}
        for e in ds[k[nth]: k[nth] + 3]:
            if sid in ("OpenROAD.GlobalPlacement", "OpenROAD.RepairDesignPostGPL", "OpenROAD.DetailedPlacement") or (e != d and step_id(e) in {s[0] for s in STAGES} - {"OpenROAD.STAPostPNR"}):
                break
            if step_id(e) in ("OpenROAD.STAPrePNR", "OpenROAD.STAMidPNR", "OpenROAD.STAPostPNR") and (e / "state_out.json").exists():
                t = json.loads((e / "state_out.json").read_text())["metrics"]
                break
        r = {"step": sid, "name": name, "cells": n, "area_um2": area, "util": util, "wirelength_um": wl, "setup_ws": t.get("timing__setup__ws"), "setup_tns": t.get("timing__setup__tns"),
             "hold_ws": t.get("timing__hold__ws"), "hold_tns": t.get("timing__hold__tns"), "slew": t.get("design__max_slew_violation__count"), "seconds": runtime_s(d)}
        raw.append(r)
        rows.append([name, num(n, 0), num(area, 0), "—" if sid == "Yosys.Synthesis" or util is None else f"{float(util) * 100:.1f}%", num(wl, 0),
                     num(r["setup_ws"], 2, True), num(r["hold_ws"], 3, True), num(r["slew"], 0)])
    if js:
        print(json.dumps(raw, ensure_ascii=False, indent=1))
        return 0
    print(table(["做完这一步", "单元", "面积 µm²", "利用率", "线长 µm", "setup", "hold", "边沿超限"], rows))
    say("setup、hold 是最差的 slack，单位 ns。sign-off 那一行取全部 corner 里最差的；上面各行是半路上的估算，只算了典型的那个 corner。单元不含填充。横线：这一步之后没有量，或者时钟树还没有做，量了不作数。")
    return 0


# ───────────────────────────────── sign-off ─────────────────────────────────
def is_typical(corner: str) -> bool:
    """典型 corner 的写法各家不同：sky130 是 nom_tt_…，IHP 是 nom_typ_…"""
    return any(w in corner for w in ("_tt_", "_typ_", "_typical_"))


def corner_rows(m: dict) -> list[dict]:
    names = sorted({k.split("corner:")[1] for k in m if k.startswith("timing__setup__ws__corner:")},
                   key=lambda c: (c.split("_")[0] != "nom", c.split("_")[0] != "min", not is_typical(c), "ss" not in c and "slow" not in c, c))
    out = []
    for c in names:
        def g(x: str, c: str = c):
            return m.get(f"{x}__corner:{c}")
        out.append({"corner": c, "setup_ws": g("timing__setup__ws"), "setup_tns": g("timing__setup__tns"), "setup_vio": g("timing__setup_vio__count"),
                    "hold_ws": g("timing__hold__ws"), "hold_tns": g("timing__hold__tns"), "hold_vio": g("timing__hold_vio__count"),
                    "slew": g("design__max_slew_violation__count"), "cap": g("design__max_cap_violation__count"), "fanout": g("design__max_fanout_violation__count")})
    return out


def power(run: Path) -> dict[str, tuple[float, float, float, float]]:
    """各个 corner 的功耗（瓦）：单元内部、充放连线、漏电、合计。汇总文件里的 power__total 没写是哪个 corner，其实是最后算完的那一个，不能用。"""
    d = find(run, "OpenROAD.STAPostPNR")
    res = {}
    for f in sorted(d.glob("*/power.rpt")) if d else []:
        m = re.search(r"^Total\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)", f.read_text(), re.M)
        if m:
            res[f.parent.name] = tuple(map(float, m.groups()))
    return res


def summary(run: Path) -> dict:
    m = load(run)
    g = m.get
    res = json.loads((run / "resolved.json").read_text()) if (run / "resolved.json").exists() else {}
    die = [float(x) for x in str(g("design__die__bbox", "0 0 0 0")).split()]
    ds = step_dirs(run)
    fills = g("design__instance__count__class:fill_cell", 0) or 0
    return {
        "period": float(res.get("CLOCK_PERIOD", 0)), "die": (die[2] - die[0], die[3] - die[1]), "die_area": g("design__die__area"), "core_area": g("design__core__area"),
        "cells": g("design__instance__count__stdcell"), "cell_area": g("design__instance__area__stdcell"), "util": g("design__instance__utilization"),
        "flops": g("design__instance__count__class:sequential_cell"), "fills": fills, "taps": g("design__instance__count__class:tap_cell"),
        "clkbuf": g("design__instance__count__class:clock_buffer"), "hold_buf": g("design__instance__count__hold_buffer"), "setup_buf": g("design__instance__count__setup_buffer"),
        "rep_buf": g("design__instance__count__class:timing_repair_buffer"), "diodes": g("antenna_diodes_count"), "wire": g("route__wirelength"), "vias": g("route__vias"),
        "setup_ws": g("timing__setup__ws"), "setup_tns": g("timing__setup__tns"), "setup_vio": g("timing__setup_vio__count"),
        "hold_ws": g("timing__hold__ws"), "hold_tns": g("timing__hold__tns"), "hold_vio": g("timing__hold_vio__count"),
        "slew": g("design__max_slew_violation__count"), "cap": g("design__max_cap_violation__count"), "fanout": g("design__max_fanout_violation__count"),
        "power": power(run),
        "ir": g("ir__drop__worst"), "ir_vpwr": g("design_powergrid__drop__worst__net:VPWR"), "ir_vgnd": g("design_powergrid__drop__worst__net:VGND"),
        "drc_route": g("route__drc_errors"), "drc_magic": g("magic__drc_error__count"), "drc_klayout": g("klayout__drc_error__count"), "xor": g("design__xor_difference__count"),
        "lvs": g("design__lvs_error__count"), "antenna": g("antenna__violating__nets"), "ant_pins": g("antenna__violating__pins"),
        "disconnected": g("design__critical_disconnected_pin__count"), "unused": g("design__disconnected_pin__count"), "pg": g("design__power_grid_violation__count"), "steps": sum((d / "state_out.json").exists() for d in ds), "seconds": sum(runtime_s(d) for d in ds),
    }


def cmd_signoff(run: Path, js: bool) -> int:
    m, s = load(run), summary(run)
    rows = corner_rows(m)
    if js:
        print(json.dumps({"summary": s, "corners": rows}, ensure_ascii=False, indent=1))
        return 0
    f = float
    print(f"时钟周期 {s['period']:g} ns（{1000 / s['period']:.1f} MHz），走完 {s['steps']} 步")
    print(f"芯片 {s['die'][0]:.1f} × {s['die'][1]:.1f} µm = {f(s['die_area']) / 1e6:.4f} mm²；摆单元的区域 {f(s['core_area']):,.0f} µm²，利用率 {f(s['util']) * 100:.1f}%")
    print(f"标准单元 {s['cells']:,} 个，{f(s['cell_area']):,.0f} µm²；另有填充 {s['fills']:,} 个")
    print(f"    其中触发器 {s['flops']:,}，时钟缓冲器 {s['clkbuf'] or 0}，流程加的缓冲器 {s['rep_buf'] or 0}，天线二极管 {s['diodes'] or 0}")
    print(f"连线 {f(s['wire']) / 1000:,.2f} mm，通孔 {s['vias']:,} 个\n")
    print(table(["corner", "setup slack", "TNS", "违例", "hold slack", "TNS", "违例", "边沿", "电容", "扇出"],
                [[r["corner"], num(r["setup_ws"], 3, True), num(r["setup_tns"], 2), num(r["setup_vio"], 0), num(r["hold_ws"], 3, True), num(r["hold_tns"], 2), num(r["hold_vio"], 0),
                  num(r["slew"], 0), num(r["cap"], 0), num(r["fanout"], 0)] for r in rows]))
    say("nom / min / max：连线的电阻电容取典型、最小、最大；tt / ss / ff：晶体管取典型、最慢、最快。slack 的单位是 ns，TNS 是所有负的 slack 之和。最后三列是超过规定的引脚数。")
    print()
    typ = next((c for c in sorted(s["power"], key=lambda c: not c.startswith("nom")) if is_typical(c)), None)
    if typ:
        a, b, c, tot = s["power"][typ]
        every = [p[3] * 1e3 for p in s["power"].values()]
        print(f"功耗 {tot * 1e3:.3f} mW（{typ}，假设每个输入平均十拍翻转一次）")
        print(f"    单元内部 {a * 1e3:.3f}，充放连线和引脚 {b * 1e3:.3f}，漏电 {c * 1e6:.4f} µW；{len(every)} 个 corner {min(every):.3f} 到 {max(every):.3f} mW")
    if s["ir"] is not None:
        print(f"压降：VPWR 最多低 {f(s['ir_vpwr']) * 1e3:.3f} mV，VGND 最多高 {f(s['ir_vgnd']) * 1e3:.3f} mV")

    def mark(v) -> str:
        return "没有查" if v is None else "0" if float(v) == 0 else f"★ {int(float(v))}"
    say("检查，应当全是 0：" + "，".join(f"{n} {mark(v)}" for n, v in (
        ("router 自查", s["drc_route"]), ("Magic DRC", s["drc_magic"]), ("KLayout DRC", s["drc_klayout"]), ("两份 GDS 互相异或", s["xor"]), ("LVS", s["lvs"]),
        ("天线", s["antenna"]), ("悬空引脚", s["disconnected"]), ("电源网格", s["pg"]))) + (f"。另有 {int(float(s['unused']))} 个输入端口没有用到" if float(s["unused"] or 0) else ""))
    return 0


def cmd_compare(runs: list[Path], js: bool) -> int:
    ss = [(r.name, summary(r)) for r in runs]
    if js:
        print(json.dumps(dict(ss), ensure_ascii=False, indent=1))
        return 0

    tns = lambda s, k: "" if not float(s[k] or 0) else f"（{int(float(s[k.replace('_ws', '_vio')] or 0))} 处）"            # noqa: E731
    rows = [
        ["时钟周期 ns", *(f"{s['period']:g}" for _, s in ss)],
        ["芯片 µm", *(f"{s['die'][0]:.0f} × {s['die'][1]:.0f}" for _, s in ss)],
        ["利用率", *(f"{float(s['util'] or 0) * 100:.0f}%" for _, s in ss)],
        ["标准单元", *(num(s["cells"], 0) for _, s in ss)],
        ["  流程加的缓冲器", *(num(s["rep_buf"], 0) for _, s in ss)],
        ["  天线二极管", *(num(s["diodes"], 0) for _, s in ss)],
        ["线长 mm", *(num(float(s["wire"] or 0) / 1000, 1) for _, s in ss)],
        ["setup slack ns", *(num(s["setup_ws"], 2, True) + (tns(s, "setup_ws") if float(s["setup_ws"] or 0) < 0 else "") for _, s in ss)],
        ["hold slack ns", *(num(s["hold_ws"], 3, True) + (tns(s, "hold_ws") if float(s["hold_ws"] or 0) < 0 else "") for _, s in ss)],
        ["边沿太慢的引脚", *(num(s["slew"], 0) for _, s in ss)],
        ["负载太重的引脚", *(num(s["cap"], 0) for _, s in ss)],
        ["DRC / LVS / 天线", *(" / ".join(num(s[k], 0) for k in ("drc_magic", "lvs", "antenna")) for _, s in ss)],
        ["功耗 mW", *(next((f"{p[3] * 1e3:.2f}" for c, p in s["power"].items() if c.startswith("nom") and is_typical(c)), "—") for _, s in ss)],
    ]
    print(table(["", *(n for n, _ in ss)], rows))
    say("slack 和两行“引脚”都取九个 corner 里最差的；功耗是典型 corner 的。")
    return 0


# ───────────────────────────────── 路径、单元、时钟 ─────────────────────────────────
def parse_path(text: str) -> dict:
    """OpenSTA 的第一条路径 → 起点、终点、逐级的单元和时间。"""
    blk = text.split("Startpoint:", 1)[1]
    blk = blk.split("\nStartpoint:", 1)[0]
    start = blk.strip().split()[0]
    end = re.search(r"Endpoint:\s*(\S+)", blk).group(1)
    slack = float(re.search(r"(-?[\d.]+)\s+slack", blk).group(1))
    stages, part = [], "data"
    for line in blk.splitlines():
        if "data arrival time" in line:
            part = "clock"
        m = re.match(r"\s*(?:(\d+)\s+([\d.]+)\s+)?(?:([\d.]+)\s+)?(-?[\d.]+)\s+(-?[\d.]+)\s+([\^v])\s+(\S+)\s+\((\S+)\)", line)
        if m:
            stages.append({"part": part, "fanout": int(m[1]) if m[1] else None, "cap": float(m[2]) if m[2] else None, "slew": float(m[3]) if m[3] else None,
                           "delay": float(m[4]), "at": float(m[5]), "edge": m[6], "pin": m[7], "cell": m[8]})
    return {"start": start, "end": end, "slack": slack, "stages": stages}


def cmd_path(run: Path, corner: str, hold: bool, js: bool) -> int:
    d = find(run, "OpenROAD.STAPostPNR")
    f = d / corner / ("min.rpt" if hold else "max.rpt")
    p = parse_path(f.read_text())
    if js:
        print(json.dumps(p, ensure_ascii=False, indent=1))
        return 0
    print(f"{'hold' if hold else 'setup'} 最紧的路径（{corner}）：{p['start']} → {p['end']}，slack {p['slack']:+.3f} ns")
    print(table(["引脚", "单元", "沿", "扇出", "负载 pF", "这一级 ns", "到达 ns"], [
        [s["pin"], s["cell"].replace("sky130_fd_sc_hd__", ""), s["edge"], num(s["fanout"], 0), num(s["cap"], 3), num(s["delay"], 3), num(s["at"], 3)] for s in p["stages"] if s["part"] == "data"], left=2))
    return 0


def cmd_fmax(run: Path, js: bool, synth: bool = False) -> int:
    """每个 corner 里，从触发器到触发器最长的一条要多久。

    流程自己的报告里也有一个 fmax，但是不能信：它在每个终点只看最差的一条路径，要是那一条碰巧从输入引脚出发，
    就整个跳过，后面更长的“触发器到触发器”也不看了，得出来的频率偏高。这里直接限定起点和终点都是触发器。"""
    period = float(json.loads((run / "resolved.json").read_text())["CLOCK_PERIOD"])
    corners = sorted((r["corner"] for r in corner_rows(load(run)) if r["corner"].startswith("nom")), key=lambda c: not is_typical(c))
    worst = [r["corner"] for r in corner_rows(load(run)) if r["corner"].startswith("max") and "ss" in r["corner"]]
    out = []
    for c in corners if synth else corners + worst:             # 没有连线，也就没有“最差的连线”这一说
        t = sta(run, c, """set p [lindex [find_timing_paths -from [all_registers -clock_pins] -to [all_registers -data_pins] -path_delay max] 0]
puts "SLACK [get_property $p slack] [get_full_name [get_property $p startpoint]] [get_full_name [get_property $p endpoint]]" """, synth)
        m = re.search(r"^SLACK (\S+) (\S+) (\S+)", t, re.M)
        if not m:
            sys.exit("OpenSTA 没有给出路径：\n" + t[-1500:])
        need = period - float(m[1])
        out.append({"corner": c, "slack": float(m[1]), "period_min": need, "mhz": 1000 / need, "start": m[2], "end": m[3]})
    if js:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0
    print(table(["corner", "slack ns", "最短周期 ns", "最高频率", "从", "到"],
                [[r["corner"], f"{r['slack']:+.3f}", f"{r['period_min']:.2f}", f"{r['mhz']:.0f} MHz", r["start"], r["end"]] for r in out]))
    say(("综合刚做完的网表，没有连线。" if synth else "") + "只算触发器到触发器；引脚上的路径要看外面的电路，不在里面。" + ("" if synth else "换一个周期重新走一遍流程，结果也会跟着变。"))
    return 0


KINDS = [   # 单元名开头, 是什么
    ("edfxtp", "带使能的触发器"), ("dfrtp", "带复位的触发器"), ("dfstp", "带置位的触发器"), ("df", "触发器"), ("sdf", "带扫描的触发器"), ("dlygate", "延迟单元"), ("dlymetal", "延迟单元"), ("dl", "锁存器"),
    ("clkdlybuf", "延迟单元"), ("clkbuf", "缓冲器（上升下降对称，多用在时钟上）"), ("clkinv", "反相器（上升下降对称）"), ("bufbuf", "缓冲器"), ("buf", "缓冲器"), ("inv", "反相器"),
    ("mux", "选择器"), ("nand", "与非"), ("nor", "或非"), ("and", "与"), ("or", "或"), ("xnor", "同或"), ("xor", "异或"), ("maj", "多数门"), ("fa", "全加器"), ("ha", "半加器"),
    ("conb", "固定的 0 和 1"), ("diode", "天线二极管"), ("tap", "阱接触"), ("a", "先与后或的复合门"), ("o", "先或后与的复合门"), ("sky130_sram", "SRAM 宏")]
FILLER = ("fill", "decap", "sky130_fd_sc_hd__fill", "sky130_ef_sc_hd__decap")


def cmd_cells(run: Path, js: bool, top: int = 16) -> int:
    """用了哪些单元：同一种功能、不同驱动能力的合在一起，按面积从大到小。"""
    from gds_read import read_def, read_lef                  # 只有这里用得着，放在里面，别的命令不必等
    from setup_gds import PDK, PDK_ROOT
    lib = PDK_ROOT / PDK / "libs.ref"
    lef = read_lef(lib / "sky130_fd_sc_hd" / "lef" / "sky130_fd_sc_hd.lef")
    for x in ("sky130_ef_sc_hd.lef",):
        if (lib / "sky130_fd_sc_hd" / "lef" / x).exists():
            read_lef(lib / "sky130_fd_sc_hd" / "lef" / x, lef)
    for f in sorted((lib / "sky130_sram_macros" / "lef").glob("*.lef")) if (lib / "sky130_sram_macros").exists() else []:
        read_lef(f, lef)
    de = next((run / "final" / "def").glob("*.def"), None) if (run / "final" / "def").exists() else None
    if not de:
        ds = [f for d in step_dirs(run) for f in d.glob("*.def")]
        de = ds[-1] if ds else sys.exit("这次运行还没有版图")
    rows: dict[str, list] = {}
    fill = [0, 0.0]
    for i in read_def(de).insts.values():
        m = lef.macros.get(i.cell)
        a = m.w * m.h if m else 0.0
        n = i.cell.split("__")[-1]
        if n.startswith(FILLER):
            fill[0] += 1
            fill[1] += a
            continue
        fn, _, size = n.rpartition("_") if "__" in i.cell else (n, "", "")
        r = rows.setdefault(fn, [0, 0.0, {}])
        r[0] += 1
        r[1] += a
        r[2][size] = r[2].get(size, 0) + 1
    if js:
        print(json.dumps({"cells": rows, "fill": fill}, ensure_ascii=False, indent=1))
        return 0
    tot = sum(r[1] for r in rows.values())
    lst = sorted(rows.items(), key=lambda kv: -kv[1][1])
    out = []
    for fn, (n, a, sizes) in lst[:top]:
        out.append([fn, next((z for k, z in KINDS if fn.startswith(k)), ""), " ".join(f"{k}:{v}" for k, v in sorted(sizes.items(), key=lambda kv: -kv[1])[:4]) + (" …" if len(sizes) > 4 else ""),
                    f"{n:,}", f"{a:,.0f}", f"{a / tot * 100:.1f}%"])
    if len(lst) > top:
        rest = lst[top:]
        out.append([f"其余 {len(rest)} 种", "", "", f"{sum(r[1][0] for r in rest):,}", f"{sum(r[1][1] for r in rest):,.0f}", f"{sum(r[1][1] for r in rest) / tot * 100:.1f}%"])
    print(table(["功能", "是什么", "驱动能力:个数", "个数", "面积 µm²", "占"], out, left=3))
    say(f"合计 {sum(r[0] for r in rows.values()):,} 个，{tot:,.0f} µm²；另有填充和去耦电容 {fill[0]:,} 个，{fill[1]:,.0f} µm²。单元名省去了前面的 sky130_fd_sc_hd__。")
    return 0


def antenna_table(rpt: Path) -> list[list[str]]:
    """天线检查的汇总表：[超了几倍, 实际的比值, 上限, 线, 引脚, 层]，从最严重的排起。"""
    rows = [[c.strip().replace("\\]", "]") for c in x.strip("│").split("│")] for x in rpt.read_text(encoding="utf-8").splitlines() if x.startswith("│")]
    return sorted(rows, key=lambda r: -float(r[0]))


def cmd_antenna(run: Path, js: bool) -> int:
    """按先后列出每一次检查和每一次修补。"""
    names = {"OpenROAD.CheckAntennas": "检查", "OpenROAD.RepairAntennasPostGRT": "global routing 之后修补", "OpenROAD.RepairAntennasPostDRT": "detailed routing 之后修补"}
    worst: list[list[str]] = []
    for d in step_dirs(run):
        if step_id(d) not in names:
            continue
        note = []                                    # 照日志里的先后：查出几处 → 换层跳过去几处、加几个二极管 → 再查
        for f in sorted(d.rglob("*.log")):
            for m in re.finditer(r"Found (\d+) antenna violations|Inserted (\d+) (jumpers|diodes)", f.read_text(errors="replace")):
                note.append(f"{m[1]} 处" if m[1] else f"换层跳线 {m[2]} 处" if m[3] == "jumpers" else f"加二极管 {m[2]} 个")
        note = " → ".join(note)
        rpt = sorted(d.rglob("antenna_summary.rpt"))
        rows = antenna_table(rpt[-1]) if rpt else []
        worst = worst or rows
        print(f"{d.name.split('-')[0]:>3}  {names[step_id(d)]}：" + (note or f"{len({r[3] for r in rows})} 条线超限"))
    if worst:
        print("\n第一次检查时最严重的几处（按 global routing 估的连线）")
        print(table(["线", "引脚", "层", "比值", "上限", "超几倍"], [[r[3], r[4], r[5], r[1], r[2], r[0]] for r in worst[:6]], left=3))
    say("比值：接在一个晶体管栅极上的金属，侧面积是栅极面积的多少倍。只算还没有接到二极管或别的单元输出时的那一段。")
    return 0


def cmd_clock(run: Path, js: bool) -> int:
    """时钟树有多大；时钟沿离开引脚以后，最早和最晚到达触发器各要多久。"""
    log = next(find(run, "OpenROAD.CTS").glob("*.log")).read_text(errors="replace")
    sinks, bufs = (int(re.search(rf"Total number of {w}: (\d+)", log)[1]) for w in ("Sinks", "Buffers Inserted"))
    from gds_pics import Design                                                    # 照最后的版图，从时钟引脚一级一级数过去
    from gds_pics_cpu import clock_tree
    ds = Design(run.parent.name, run.name)
    deep = clock_tree(ds, ds.final)["level"].values()
    a, b = min(deep), max(deep)
    print(f"从时钟引脚到 {sinks:,} 个触发器，插了 {bufs} 个缓冲器；每条路上经过 {a if a == b else f'{a} 到 {b}'} 个")
    rows = []
    for c in ("nom_tt_025C_1v80", "max_ss_100C_1v60", "min_ff_n40C_1v95"):
        t = arrivals(run, c)
        a, b = min(t, key=t.get), max(t, key=t.get)
        rows.append([c, f"{t[a]:.3f}", f"{t[b]:.3f}", f"{t[b] - t[a]:.3f}"])
    print(table(["corner", "最早到 ns", "最晚到 ns", "相差 ns"], rows))
    say("时刻从时钟引脚的上升沿算起，用版图上真实的连线算。最后一列就是全芯片最大的 skew。")
    return 0


def cmd_congestion(run: Path, js: bool) -> int:
    """global routing 把芯片分成小方格，算每一层有多少条轨道可用、要用多少。"""
    d = find(run, "OpenROAD.GlobalRouting", 0)
    log = next(d.glob("*.log")).read_text(errors="replace")
    rows = []
    for m in re.finditer(r"^(met\d|Total)\s+(\d+)\s+(\d+)\s+([\d.]+)%\s+\d+ /\s+\d+ /\s+(\d+)", log, re.M):
        name = "合计" if m[1] == "Total" else f"第 {m[1][-1]} 层（{'横' if int(m[1][-1]) % 2 else '竖'}）"
        rows.append([name, f"{int(m[2]):,}", f"{int(m[3]):,}", m[4] + "%", m[5]])
    print(table(["层", "可用的轨道", "要用的轨道", "用掉", "超出"], rows))
    say("单位是“一条轨道穿过一个小方格”。超出不是 0，说明有的地方要走的线比轨道多，detailed routing 多半会失败。")
    return 0


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0

    def opt(name: str, default: str) -> str:
        return argv[argv.index(name) + 1] if name in argv else default
    js = "--json" in argv
    what, design = argv[0], argv[1]
    base = BUILD / design
    if what == "compare":
        tags = [t for t in argv[2:] if not t.startswith("--")]
        for t in tags:
            need_final(design, t)
        return cmd_compare([base / t for t in tags], js)
    run = base / opt("--tag", "run")
    if what not in ("stages", "congestion") or not list(run.glob("*-openroad-floorplan")):      # 这两样半路上也能看
        need_final(design, run.name)
    if what == "stages":
        return cmd_stages(run, js)
    if what == "signoff":
        return cmd_signoff(run, js)
    if what == "path":
        hold = "--hold" in argv
        return cmd_path(run, opt("--corner", "min_ff_n40C_1v95" if hold else "max_ss_100C_1v60"), hold, js)
    if what == "fmax":
        return cmd_fmax(run, js, "--synth" in argv)
    if what == "cells":
        return cmd_cells(run, js)
    if what == "clock":
        return cmd_clock(run, js)
    if what == "congestion":
        return cmd_congestion(run, js)
    if what == "antenna":
        return cmd_antenna(run, js)
    print("不认识的命令：", what)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

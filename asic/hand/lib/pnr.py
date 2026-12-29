"""大家共用的一份布局布线脚本：同样的行、同样的引脚、同样的约束，只有“谁来摆”可以不同。布完线，提取真实的电阻电容，再算时序和功耗。

    r = run({"name": "add32_tool", "net": m, "util": 0.75, "period": 1300})             工具来摆
    r = run({"name": "add32_mine", "net": m, "rows": 10, "sites": 126, "place": 坐标})  照给定的坐标
    print(line(r))

case 里可以写：
    name      结果放在 asic/hand/build/pnr/<name>/
    net       网表（cellnet 的 module()，或者 .v 文件的路径，那就还要写 top）
    period    时序目标，ps。工具按它换大小号、插缓冲器；不用工具动手时不影响结果
    clock     时钟端口的名字；不写就是组合电路
    util, aspect   工具自己定大小：摆之前占几成，长是高的几倍          rows, sites   或者直接给几行、每行几格（一格 0.46 µm，一行 2.72 µm）
    pins      "free" 让工具挑；或者 {"top": [从左到右], "bottom": […], "left": [从下到上], "right": […]}；不写时用 datapath_pins()
    place     {实例: (格, 行, 方向)}，方向是 R0、MY（左右翻）、MX、R180。只写了一部分，就把这些钉住，其余由工具摆
    repair    True：允许工具换大小号、插缓冲器（全部坐标都给了就不会）。False：网表原样不动，摆的时候也不看时序，因为 -timing_driven 自己就会插缓冲器、换大小号
    improve   False：不做 improve_placement。这一步把单元往一起拉，线会短，可是不看挤不挤；线多的电路会被拉成一团，三成满也布不通。工具这一边有它、没有它都要试
    routable  True：摆的时候估一估哪里线太多，把那里的单元撑开（-routability_driven）
    tight     True：摆得很满（九成以上）时用，不按引脚多少把单元撑开
    cts       "tool" 工具长时钟树（有时钟时的默认）；"own" 网表里已经有自己的时钟树；None 当成理想时钟
    cts_args  长时钟树时另加的选项。有时钟门控或锁存器的写脉冲时试试 "-clk_nets <时钟的线名>"：树只长到门为止。默认会在每个门后面再长一棵，再拿一串延迟单元去配平，又大又费电；
              代价是门要自己推动一整组，记得把门换大
    straps    竖着的电源条，{"pitch": 40, "width": 1.6, "offset": 10}，µm；不写就只有每行的电源轨
    macros    [{"inst":…, "lef":…, "lib":…, "gds":…, "at": (x, y), "orient": "R0"}]，坐标从核心区左下角算起，µm
    sdc       另外要加的约束（Tcl 文字）          layers   信号用哪几层，默认 met1-met5          iters   布线最多几轮          threads
    activity  功耗用的翻转率
    rc        布线以前，工具按什么估一根线的电阻电容："real" 是 OpenROAD 的作者给这个库配的值，"lef" 是 LEF 里的值，电容只有提取出来的一半左右
              不写就是 "lef"。要让工具修时序、再和它比大小，一定写 "real"：不然它以为线很轻，该放大的不放大，输得冤枉

坑：OpenROAD 的 extract_parasitics 会把布线器打的最小面积补丁从数据库里抹掉，所以先写版图，再提取；提取在另一个进程里做，不受 rc 选项影响。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
from cellnet import LIB, PDK as P, ROOT  # noqa: E402
from gds import PDK_ROOT, VENV, native_env  # noqa: E402

OUT = J.WORK / "pnr"
SITE, ROW, EDGE, EX = 0.46, 2.72, 2.72, 2.76                      # 四周留一行高、六格宽
# 每 µm 的电容（pF）和电阻（kΩ），取自 OpenROAD-flow-scripts 的 flow/platforms/sky130hd/setRC.tcl（BSD-3-Clause，2026-12-28 查阅）。
# LEF 里的电容没有算旁边的线，布线以前的估计会轻一半，工具就不知道该把哪里放大：github.com/fossi-foundation/open-pdks/issues/574
RC = {"li1": (1.499e-04, 7.176e-02), "met1": (1.72375e-04, 1.20565e-03), "met2": (1.36233e-04, 1.22132e-03), "met3": (2.14962e-04, 1.66281e-04), "met4": (1.48128e-04, 1.68093e-04),
      "met5": (1.54087e-04, 1.83558e-05)}


def pdk() -> Path:
    """版图工具用的整份 sky130A。"""
    hits = sorted((PDK_ROOT / "ciel/sky130/versions").glob("*/sky130A")) or [PDK_ROOT / "sky130A"]
    if not hits[0].exists() or not (VENV / "bin/openroad").exists():
        sys.exit("要有版图工具：在课程根目录运行 python3 tools/setup.py --gds")
    return hits[0]


def ref() -> Path:
    return pdk() / "libs.ref/sky130_fd_sc_hd"


_width: dict[str, int] = {}


def widths() -> dict[str, int]:
    """每个单元占几格。"""
    if not _width:
        for f in (ref() / "lef").glob("*.lef"):
            for m in re.finditer(r"^MACRO (\S+)\n(.*?)^END \1", f.read_text(encoding="utf-8"), re.M | re.S):
                _width[m[1]] = round(float(re.search(r"SIZE\s+([\d.]+)\s+BY", m[2])[1]) / SITE)
    return _width


def bit(name: str, i: int, n: int) -> str:
    return f"{name}[{i}]" if n > 1 else name


def datapath_pins(m: dict, clock: str | None = None) -> dict:
    """数据通路的习惯：输入在上边，输出在下边，第 0 位在右，同一位的挨在一起。"""
    side = {}
    for where, way in (("top", "input"), ("bottom", "output")):
        rows = [(-(i + 0.5) / len(p["bits"]), k, bit(k, i, len(p["bits"]))) for k, p in m["ports"].items() if p["direction"] == way and k != clock for i in range(len(p["bits"]))]
        side[where] = [n for _, _, n in sorted(rows)]
    if clock:
        side["left"] = [clock]
    return side


def pin_xy(pins: dict, w: float, h: float) -> dict[str, tuple]:
    """每个引脚在哪里，µm，从芯片左下角算起：均匀排开，落在布线的格子上。"""
    out = {}
    for side, names in pins.items():
        for k, n in enumerate(names):
            f = (k + 0.5) / len(names)
            if side in ("top", "bottom"):
                x = round((EX + w * f - 0.23) / 0.46) * 0.46 + 0.23
                out[n] = (x, h + 2 * EDGE if side == "top" else 0.0, "met2")
            else:
                y = round((EDGE + h * f - 0.34) / 0.68) * 0.68 + 0.34
                out[n] = (0.0 if side == "left" else w + 2 * EX, y, "met3")
    return out


def shape(m: dict, case: dict) -> tuple[int, float]:
    if "rows" in case:
        return case["rows"], round(case["sites"] * SITE, 3)
    wid = widths()
    area = sum(wid.get(c["type"], 0) for c in m["cells"].values()) * SITE * ROW / case.get("util", 0.75)
    rows = max(4, round((area / case.get("aspect", 1.6)) ** 0.5 / ROW))
    return rows, round(-(-area / rows / ROW // SITE) * SITE, 3)


def script(case: dict, m: dict) -> list[str]:
    rows, w = shape(m, case)
    h, ck, top, macros = rows * ROW, case.get("clock"), m.get("top", "top"), case.get("macros", [])
    cts = case.get("cts", "tool" if ck else None)
    o = [f"read_lef {next((ref() / 'techlef').glob('*__nom.tlef'))}"] + [f"read_lef {f}" for f in [*sorted((ref() / 'lef').glob('*.lef')), *(x["lef"] for x in macros)]]
    o += [f"read_liberty {f}" for f in dict.fromkeys([LIB["tt"], *(x["lib"] for x in macros)])] + ["read_verilog net.v", f"link_design {top}"]
    o += [f"create_clock -name c -period {case['period'] / 1000}" + (f" [get_ports {ck}]" if ck else ""), f"set_input_delay 0 -clock c {'[all_inputs -no_clocks]' if ck else '[all_inputs]'}", "set_output_delay 0 -clock c [all_outputs]",
          f"set_input_transition {P['slew']} [all_inputs]", f"set_load {P['load_ff'] / 1000} [all_outputs]", case.get("sdc", ""),
          "set_dont_use {sky130_fd_sc_hd__lpflow* sky130_fd_sc_hd__probe* sky130_fd_sc_hd__clk* sky130_fd_sc_hd__dly*}",
          f"initialize_floorplan -die_area {{0 0 {w + 2 * EX:.3f} {h + 2 * EDGE:.3f}}} -core_area {{{EX} {EDGE} {EX + w:.3f} {EDGE + h:.3f}}} -site unithd"]
    tr: dict = {}
    for x in (pdk() / "libs.tech/librelane/sky130_fd_sc_hd/tracks.info").read_text(encoding="utf-8").split("\n"):
        if x.strip():
            layer, axis, off, pitch = x.split()
            tr.setdefault(layer, {})[axis] = (off, pitch)
    o += [f"make_tracks {l} -x_offset {t['X'][0]} -x_pitch {t['X'][1]} -y_offset {t['Y'][0]} -y_pitch {t['Y'][1]}" for l, t in tr.items()]
    put = "set i [[ord::get_db_block] findInst {{{}}}]; $i setOrient {}; $i setLocation {} {}; $i setPlacementStatus {}"
    for x in macros:
        o += [put.format(x["inst"], x.get("orient", "R0"), round((EX + x["at"][0]) * 1000), round((EDGE + x["at"][1]) * 1000), "FIRM")]
    if macros:
        o += ["cut_rows -halo_width_x 2 -halo_width_y 2"]
    o += ["tapcell -distance 13 -tapcell_master sky130_fd_sc_hd__tapvpwrvgnd_1", "# AFTER_TAPS",
          "add_global_connection -net VPWR -inst_pattern .* -pin_pattern {^VPWR$|^VPB$|^vccd1$} -power", "add_global_connection -net VGND -inst_pattern .* -pin_pattern {^VGND$|^VNB$|^vssd1$} -ground", "global_connect",
          "set_voltage_domain -name CORE -power VPWR -ground VGND", "define_pdn_grid -name g -starts_with POWER -voltage_domain CORE", "add_pdn_stripe -grid g -layer met1 -width 0.48 -followpins"]
    if case.get("straps"):
        s = case["straps"]
        o += [f"add_pdn_stripe -grid g -layer met4 -width {s.get('width', 1.6)} -pitch {s['pitch']} -offset {s.get('offset', s['pitch'] / 4)} -starts_with POWER", "add_pdn_connect -grid g -layers {met1 met4}"]
        if macros:
            o += ["define_pdn_grid -macro -default -name m -starts_with POWER -halo {2 2}", "add_pdn_connect -grid m -layers {met4 met5}"]
    o += ["pdngen"]
    pins = case.get("pins", datapath_pins(m, ck))
    if pins != "free":
        for n, (x, y, layer) in pin_xy(pins, w, h).items():
            o += [f"place_pin -pin_name {{{n}}} -layer {layer} -location {{{x:.3f} {y:.3f}}} -pin_size {{{'0.14 0.5' if layer == 'met2' else '0.5 0.3'}}} -force_to_die_boundary"]
    if case.get("rc", "lef") == "real":
        o += [f"set_layer_rc -layer {l} -capacitance {c} -resistance {r}" for l, (c, r) in RC.items()]
    o += ["set_wire_rc -signal -layer met2", "set_wire_rc -clock -layer met3", f"set_routing_layers -signal {case.get('layers', 'met1-met5')} -clock met2-met5", "set_global_routing_layer_adjustment met1 0.3"]
    place = case.get("place") or {}
    whole = len(place) >= sum(c["type"] in widths() for c in m["cells"].values()) and bool(place)
    for inst, (x, y, r) in place.items():
        o += [put.format(inst, r, round((EX + x * SITE) * 1000), round((EDGE + y * ROW) * 1000), "PLACED" if whole else "FIRM")]
    fix = case.get("repair", True) and not whole
    legal = ["detailed_placement", "check_placement -verbose"]
    if not whole:
        den = f"{min(0.98, case.get('density', case.get('util', 0.75) + 0.08)):.2f}" + (" -disable_pin_density_adjust" if case.get("tight") else "")
        if pins == "free":
            o += [f"global_placement -skip_io -density {den}", "place_pins -hor_layers met3 -ver_layers met2"]
        o += [f"global_placement -density {den}" + (" -timing_driven" if fix else "") + (" -routability_driven" if case.get("routable") else ""), "estimate_parasitics -placement"]
        if fix:
            o += ["repair_design", "repair_timing -setup -repair_tns 100"]
        o += ["detailed_placement", *(["improve_placement"] if case.get("improve", True) else []), "optimize_mirroring", "check_placement -verbose"]
    else:
        o += ["check_placement -verbose"]
    if cts == "tool":
        o += ["clock_tree_synthesis -root_buf sky130_fd_sc_hd__clkbuf_16 -buf_list {sky130_fd_sc_hd__clkbuf_8 sky130_fd_sc_hd__clkbuf_4 sky130_fd_sc_hd__clkbuf_2} -sink_clustering_enable" + (" " + case["cts_args"] if case.get("cts_args") else ""), "set_propagated_clock [all_clocks]", "estimate_parasitics -placement", *legal]
        if fix:
            o += ["repair_timing -setup -repair_tns 100", "repair_timing -hold", *legal]
    elif cts == "own":
        o += ["set_propagated_clock [all_clocks]"]
    if fix:
        o += ["global_route -allow_congestion", "estimate_parasitics -global_routing", "repair_timing -setup -repair_tns 100", *(["repair_timing -hold"] if ck else []), *legal]
    fills = "sky130_fd_sc_hd__fill_8 sky130_fd_sc_hd__fill_4 sky130_fd_sc_hd__fill_2 sky130_fd_sc_hd__fill_1"
    o += ["global_route -guide_file route.guide -allow_congestion", f"detailed_route -output_drc drc.rpt -droute_end_iter {case.get('iters', 40)} -verbose 1", "check_antennas", f"filler_placement {{{fills}}}", "global_connect",
          "write_def out.def", "write_db out.odb", f"write_verilog -remove_cells {{sky130_fd_sc_hd__tapvpwrvgnd_1 {fills}}} out.v", "write_verilog -include_pwr_gnd pg.v", "exit"]
    return [x for x in o if x]


def extraction(case: dict) -> list[str]:
    """提取另开一个进程，从 LEF 和布好线的 DEF 重新读起：set_layer_rc 会改数据库里每层的电阻，接着提取的话，尺子就跟着变了。"""
    lefs = [next((ref() / "techlef").glob("*__nom.tlef")), *sorted((ref() / "lef").glob("*.lef")), *(x["lef"] for x in case.get("macros", []))]
    return [*(f"read_lef {f}" for f in lefs), "read_def out.def", "define_process_corner -ext_model_index 0 X",
            f"extract_parasitics -ext_model_file {pdk() / 'libs.tech/librelane/rules.openrcx.sky130A.nom.calibre'} -lef_res", "write_spef net.spef", "exit"]


UP = {"L1M1": ("li1", "met1"), "M1M2": ("met1", "met2"), "M2M3": ("met2", "met3"), "M3M4": ("met3", "met4"), "M4M5": ("met4", "met5")}


def wires(d: Path) -> tuple[dict, dict, int]:
    """从 DEF 里数出每根信号线多长、每层多长（µm）、过孔几个。DEF 里一段折线接着写，遇到过孔就换层。"""
    text = (d / "out.def").read_text(encoding="utf-8")
    nets = re.search(r"^NETS .*?^END NETS", text, re.M | re.S)[0]
    total, layers, vias = {}, {}, 0
    for name, body in re.findall(r"^\s*- (\S+)(.*?);", nets, re.M | re.S):
        k = body.find("+ ROUTED")
        if k < 0:
            continue
        for chain in re.split(r"\bNEW\b", body[k + 8:]):
            chain = re.sub(r"\([^()]*\)\s*RECT \([^)]*\)", "", chain)
            layer, at = None, None
            for t in re.finditer(r"\(\s*(\*|-?\d+)\s+(\*|-?\d+)[^)]*\)|([A-Za-z]\w*)", chain):
                if t[3]:
                    if layer is None:
                        layer = t[3]
                    elif t[3][:4] in UP:
                        a, b = UP[t[3][:4]]
                        layer, vias = (b if layer == a else a), vias + 1
                    continue
                now = (at[0] if t[1] == "*" else int(t[1]), at[1] if t[2] == "*" else int(t[2])) if at else (int(t[1]), int(t[2]))
                if at:
                    n = (abs(now[0] - at[0]) + abs(now[1] - at[1])) / 1000
                    total[name], layers[layer] = total.get(name, 0) + n, layers.get(layer, 0) + n
                at = now
    return total, layers, vias


def prepare(case: dict) -> tuple[Path, dict]:
    d = OUT / case["name"]
    d.mkdir(parents=True, exist_ok=True)
    m = case["net"] if isinstance(case["net"], dict) else C.read(case["net"], case["top"], [x["lib"] for x in case.get("macros", [])])
    if isinstance(case["net"], dict):
        C.write(m, d / "net.v")
    else:
        (d / "net.v").write_text(Path(case["net"]).read_text(encoding="utf-8"), encoding="utf-8")
    (d / "run.tcl").write_text("\n".join(script(case, m)) + "\n", encoding="utf-8")
    (d / "extract.tcl").write_text("\n".join(extraction(case)) + "\n", encoding="utf-8")
    return d, m


def openroad(d: Path, tcl: str = "run.tcl", log: str = "run.log", threads: int = 2, limit: int = 7200) -> int:
    with open(d / log, "w", encoding="utf-8") as f:
        return subprocess.run(["openroad", "-exit", "-no_splash", "-threads", str(threads), tcl], cwd=d, env=native_env(threads), stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, timeout=limit).returncode


def run(case: dict) -> dict:
    d, m = prepare(case)
    for old in ("net.spef", "out.def", "result.json"):
        (d / old).unlink(missing_ok=True)
    rc = openroad(d, threads=case.get("threads", 2), limit=case.get("limit", 7200))
    log = (d / "run.log").read_text(encoding="utf-8", errors="replace")
    if not rc and (d / "out.def").exists():
        rc = openroad(d, "extract.tcl", "extract_rc.log", threads=1, limit=1800)
        log += (d / "extract_rc.log").read_text(encoding="utf-8", errors="replace")
    if rc or not (d / "net.spef").exists():
        why = "\n".join([x for x in log.split("\n") if "ERROR" in x or "rror:" in x][:3]) or log[-300:]
        return {"name": case["name"], "error": why}
    ck, macros = case.get("clock"), case.get("macros", [])
    t = J.sta_run(d, "out.v", m.get("top", "top"), "net.spef", clock=ck, activity=case.get("activity", 0.2), libs=[x["lib"] for x in macros], extra=case.get("sdc", ""), propagated=bool(ck) and case.get("cts", "tool") is not None)
    net, layer, vias = wires(d)
    cells = re.findall(r"^\s*(sky130_fd_sc_hd__\w+) ", (d / "out.v").read_text(encoding="utf-8"), re.M)
    rows = [int(x) for x in re.findall(r"^ROW .*? DO (\d+) BY", (d / "out.def").read_text(encoding="utf-8"), re.M)]
    core = sum(rows) * SITE * ROW
    drc = (d / "drc.rpt").read_text(encoding="utf-8").count("violation type") if (d / "drc.rpt").exists() else 0
    n_rows, w = shape(m, case)
    r = {"name": case["name"], "cells": len(cells), "cell_area": sum(widths()[c] for c in cells) * SITE * ROW, "core": core, **t, "wire": sum(net.values()), "vias": vias, "drc": drc,
         "layers": {k: round(v) for k, v in sorted(layer.items())}, "width": w, "height": n_rows * ROW}
    r["util"] = r["cell_area"] / core
    (d / "result.json").write_text(json.dumps(r), encoding="utf-8")
    return r


HEAD = f"{'':<40}{'单元':>5}{'单元面积':>7}{'核心面积':>7}{'填充':>5}{'延迟 ps':>8}{'功耗 µW':>9}{'线长 µm':>8}{'过孔':>6}  规则"


def line(r: dict) -> str:
    if "error" in r:
        return f"{r['name']:<40} 没有做成：{r['error'][:200]}"
    return (f"{r['name']:<40}{r['cells']:>7}{r['cell_area']:>11.0f}{r['core']:>11.0f}{100 * r['util']:>6.0f}%{r['delay']:>9.0f}{r['power']:>10.1f}{r['wire']:>10.0f}{r['vias']:>8}  {r['drc']}"
            + (f"  hold {r['hold']:+.0f} ps" if r.get("hold") is not None else ""))

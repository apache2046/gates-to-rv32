"""自己的流程：同样的工具（OpenROAD、OpenRCX、OpenSTA、Magic、Netgen），七十五步并成三个脚本，中间哪一步都插得进手。

    r = place(case)          划地、铺电源、摆放、修边沿、时钟树、修 setup 和 hold、global routing；停下来估一次时序
    r = route(case)          布线、修天线、放填充、提取三套电阻电容，九个 corner 各算一遍时序和功耗
    r = signoff(case)        Magic DRC、Netgen LVS
    print(line(r))

case 里可以写（括号里是不写时的值，和 asic/gds/designs/rv32 一样）：
    name, net, top           名字；门级网表的路径；顶层模块名（rv32_top）
    period                   时钟周期，ns（20）                  sdc        另外要加的约束
    push                     摆放、修时序时把周期说短几成（0）：估的线总比真的短，熟手会先留出余量。量的时候按真的周期
    util, aspect             摆之前占几成（0.5）、高是宽的几倍（1）；或者 die = (宽, 高)，µm
    density                  global placement 摊到多满（占几成再加 0.1）
    slew_margin, cap_margin  修边沿、修负载时多留几成余地（50, 50）
    hold_margin, setup_margin  修时序时多留多少 ns（0.1, 0.05）
    timing_driven            摆的时候看不看时序（False）
    routability, pins_spread 摆的时候给挤的地方、脚多的单元多占一点地方（True，True）；想挤得很满时关掉
    cts                      "tool"；或者 "own"：网表里已经有自己的时钟树；再加 cts_args：给工具的开关
    fanout, max_tran         约束（10, 0.75）
    ports                    True：每个引脚后面放一个缓冲器
    pins                     None 让工具挑；或者 {引脚: (x, y, 层, 宽, 高)}，µm，从芯片左下角算起
    coords                   {实例: (格, 行, 方向)}：全部单元的坐标，工具一个也不摆；repair_design 写 True 才许它换大小、插缓冲器
    keepout                  (x0, y0, x1, y1)，µm：这一块地方，除了钉在里面的，别的单元不许进
    own_taps                 [(行, 格)]：井抽头自己摆，行两头也不再放去耦电容
    upto                     "repair"：照 coords 摆好，让工具修边沿、修时序，新添的单元放在哪里算哪里，不摆合法，交回来由我们接着摆
                             "gpl"：全局摆放、摆合法以后就停，只要一份草稿（时钟当成理想的，什么也不修）
    rc                       "real"：估线时用实测的每层电阻电容；"lef"：照 LEF 里的，也就是流程的默认
    fixed                    {实例: (x µm, y µm, 方向)}：钉死不动；坐标从核心区左下角算起
    hooks                    {"after_floorplan": "Tcl …", "before_gpl": …, "after_gpl": …, "after_cts": …, "before_route": …, "before_ant": …}
    macros                   宏：[{"inst", "lef", "lib", "gds", "spice", "at": (x, y), "orient"}]；macro_halo：周围几 µm 不放单元（10, 10）
    post_grt                 全局布线以后再修几遍时序（工具那几方两遍；手工的核自己照路线补 hold，也是两遍）
    first                    哪个 corner 排第一（tt）。修边沿的那一步看着只照第一个 corner 量：tt 里 1.2 ns 的边沿，到了 ss 要 2 ns 以上
    post_design              True：全局布线以后也再修一遍边沿和负载；"last"：放在修时序后面
    pins_avoid               芯片的引脚不许放在哪几段边上，例如 ["top:*", "left:158-262"]，µm
    sdc_all                  整份约束换掉，周期写成 @T@
    dont_use                 再加几种不许用的单元
    improve                  摆合法以后做几遍 improve_placement（0）：在合法的位置之间再搜一遍，线能短一成多。LibreLane 没有这个开关
    unbuffer                 True：摆完先把综合留下的缓冲器全拆掉，再照摆放重新插
    spread, pad, wl_coef, gpl_args, pin_args, rd_args, setup_args, hold_first, early_hold
                             global placement 的密度比平均高多少、单元左右各留几格、线长的权重；几条命令各自再加的开关；先修 hold；布线以前修不修 hold
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "asic/hand/lib"), str(ROOT / "tools")]
import pnr  # noqa: E402
import signoff as S  # noqa: E402
from gds import VENV, native_env  # noqa: E402

OUT = HERE / "build" / "flow"
CORNERS = {"tt": "tt_025C_1v80", "ss": "ss_100C_1v60", "ff": "ff_n40C_1v95"}
NINE = [(w, c) for w in ("nom", "min", "max") for c in ("tt", "ss", "ff")]
DONT = "sky130_fd_sc_hd__lpflow* sky130_fd_sc_hd__probe* sky130_fd_sc_hd__clkdlybuf4s*"
FILL = "sky130_fd_sc_hd__decap_12 sky130_fd_sc_hd__decap_8 sky130_fd_sc_hd__decap_6 sky130_fd_sc_hd__decap_4 sky130_fd_sc_hd__decap_3 sky130_fd_sc_hd__fill_8 sky130_fd_sc_hd__fill_4 sky130_fd_sc_hd__fill_2 sky130_fd_sc_hd__fill_1"
SITE, ROW = pnr.SITE, pnr.ROW


def lib(c: str) -> Path:
    return pnr.ref() / "lib" / f"sky130_fd_sc_hd__{CORNERS[c]}.lib"


def lefs(kind: str = "nom") -> list[str]:
    return [f"read_lef {pnr.ref() / 'techlef' / f'sky130_fd_sc_hd__{kind}.tlef'}"] + [f"read_lef {f}" for f in sorted((pnr.ref() / "lef").glob("*.lef"))]


def sdc(case: dict) -> str:
    """和 core/core.sdc 说的是同一件事，流程自带的那一半也摊开写在这里。"""
    t, clk = case.get("period", 20.0), case.get("clock", "clk")
    if "sdc_all" in case:                                      # 整份换掉，周期写成 @T@
        return case["sdc_all"].replace("@T@", str(t)) + case.get("sdc", "")
    text = f"""create_clock -name clk -period {t} [get_ports {clk}]
set in [all_inputs -no_clocks]
set_driving_cell -lib_cell sky130_fd_sc_hd__clkinv_2 -pin Y [get_ports {clk}]
set_driving_cell -lib_cell sky130_fd_sc_hd__inv_2 -pin Y $in
set_max_fanout {case.get('fanout', 10)} [current_design]
set_max_transition {case.get('max_tran', 0.75)} [current_design]
set_max_capacitance {case.get('max_cap', 0.2)} [current_design]
set_input_delay {0.2 * t} -clock clk $in
set_output_delay {0.2 * t} -clock clk [all_outputs]
set_load 0.033442 [all_outputs]
set_clock_uncertainty 0.25 [get_clocks clk]
set_clock_transition 0.15 [get_clocks clk]
set_timing_derate -early 0.95
set_timing_derate -late 1.05
"""
    if "io" in case:
        return text + case["io"]
    return text + f"""set addr [get_ports {{imem_addr[*] dmem_addr[*] dmem_re}}]
set data [get_ports {{imem_rdata[*] dmem_rdata[*]}}]
set_output_delay -max {0.45 * t} -clock clk $addr
set_input_delay -max {0.75 * t} -clock clk $data
set_input_delay -min {0.10 * t} -clock clk $data
""" + case.get("sdc", "")


def tracks() -> list[str]:
    tr: dict = {}
    for x in (pnr.pdk() / "libs.tech/librelane/sky130_fd_sc_hd/tracks.info").read_text(encoding="utf-8").split("\n"):
        if x.strip():
            layer, axis, off, pitch = x.split()
            tr.setdefault(layer, {})[axis] = (off, pitch)
    return [f"make_tracks {l} -x_offset {t['X'][0]} -x_pitch {t['X'][1]} -y_offset {t['Y'][0]} -y_pitch {t['Y'][1]}" for l, t in tr.items()]


def pdn(case: dict) -> list[str]:
    s = {"vpitch": 153.6, "voff": 16.32, "hpitch": 153.18, "hoff": 16.65, **case.get("pdn", {})}
    o = ["add_global_connection -net VPWR -inst_pattern .* -pin_pattern {^VPWR$|^VPB$|^vccd1$} -power", "add_global_connection -net VGND -inst_pattern .* -pin_pattern {^VGND$|^VNB$|^vssd1$} -ground", "global_connect",
         "set_voltage_domain -name CORE -power VPWR -ground VGND", "define_pdn_grid -name g -starts_with POWER -voltage_domain CORE -pins {met4 met5}",
         f"add_pdn_stripe -grid g -layer met4 -width 1.6 -pitch {s['vpitch']} -offset {s['voff']} -spacing 1.7 -starts_with POWER -extend_to_core_ring",
         f"add_pdn_stripe -grid g -layer met5 -width 1.6 -pitch {s['hpitch']} -offset {s['hoff']} -spacing 1.7 -starts_with POWER -extend_to_core_ring", "add_pdn_connect -grid g -layers {met4 met5}",
         "add_pdn_stripe -grid g -layer met1 -width 0.48 -followpins", "add_pdn_connect -grid g -layers {met1 met4}"]
    if case.get("macros"):
        o += ["define_pdn_grid -macro -default -name m -starts_with POWER -halo {{{} {}}}".format(*case.get("macro_halo", (10, 10))), "add_pdn_connect -grid m -layers {met4 met5}"]
    return o + ["pdngen"]


# 布线以前，工具按每微米多少电容、多少电阻来估一根线。sky130 的 LEF 里写的电容只有真实的一半左右，流程却默认用它。
# 下面是 OpenROAD-flow-scripts 给 sky130hd 用的一组（flow/platforms/sky130hd/setRC.tcl，2026-12-28 读取）：电容 pF/µm，电阻 kΩ/µm
RC = {"li1": (1.499e-04, 7.176e-02), "met1": (1.72375e-04, 1.20565e-03), "met2": (1.36233e-04, 1.22132e-03), "met3": (2.14962e-04, 1.66281e-04), "met4": (1.48128e-04, 1.68093e-04), "met5": (1.54087e-04, 1.83558e-05)}


def wire_rc(case: dict) -> str:
    """摆放阶段估一根信号线：流程的默认是全当成 met2；也可以自己给一个平均值 (pF/µm, kΩ/µm)。"""
    return "set_wire_rc -signal -capacitance {} -resistance {}".format(*case["wire_rc"]) if "wire_rc" in case else "set_wire_rc -signal -layer met2"


def layer_rc() -> list[str]:
    return [f"set_layer_rc -layer {k} -capacitance {c} -resistance {r}" for k, (c, r) in RC.items()]


PUT = "set i [$block findInst {{{}}}]; $i setOrient {}; $i setLocation {} {}; $i setPlacementStatus {}"


# 每个路径组各给一条最差的（普通的一组，时钟门控又是一组），所以要自己再取最小
WORST = "proc worst {args} { set m 1e9; foreach p [find_timing_paths {*}$args] { set s [get_property $p slack]; if {$s < $m} { set m $s } }; return $m }"


def measure(tag: str) -> list[str]:
    """问几个数，打印成 `M 名字 值`，后面好找。"""
    out = [f'puts "M {tag}.cells [llength [$block getInsts]]"']
    for c in CORNERS:
        out += [f'puts "M {tag}.setup.{c} [worst -path_delay max -corner {c}]"', f'puts "M {tag}.hold.{c} [worst -path_delay min -corner {c}]"']
    return out + [f'puts "M {tag}.end"']


def place_script(case: dict) -> list[str]:
    top, hk = case.get("top", "rv32_top"), case.get("hooks", {})
    macros = case.get("macros", [])
    first = case.get("first", "tt")
    o = [WORST, "define_corners " + " ".join(sorted(CORNERS, key=lambda c: c != first))] + [f"read_liberty -corner {c} {lib(c)}" for c in CORNERS] + [f"read_liberty -corner {c} {x['lib']}" for x in macros for c in CORNERS] + lefs() + [f"read_lef {x['lef']}" for x in macros]
    o += ["read_verilog net.v", f"link_design {top}", "source place.sdc", "set block [ord::get_db_block]", f"set_dont_use {{{DONT} {case.get('dont_use', '')}}}"]
    mx, my = 12 * SITE, 4 * ROW
    if "die" in case:
        w, h = case["die"]
        o += [f"initialize_floorplan -site unithd -die_area {{0 0 {w} {h}}} -core_area {{{mx} {my} {w - mx} {h - my}}}"]
    else:
        o += [f"initialize_floorplan -site unithd -utilization {100 * case.get('util', 0.5)} -aspect_ratio {case.get('aspect', 1.0)} -core_space {{{my} {my} {mx} {mx}}}"]
    o += tracks()
    for x in macros:
        o += [PUT.format(x["inst"], x.get("orient", "R0"), round(1000 * x["at"][0]), round(1000 * x["at"][1]), "FIRM")]
    hx, hy = case.get("macro_halo", (10, 10))
    o += [f"cut_rows -halo_width_x {hx} -halo_width_y {hy}"] if macros else []
    o += [hk.get("after_floorplan", "")]
    if "own_taps" in case:
        o += ["set tap [[ord::get_db] findMaster sky130_fd_sc_hd__tapvpwrvgnd_1]"]
        o += [f"odb::dbInst_create $block $tap tap_{r}_{s}; " + PUT.format(f"tap_{r}_{s}", "R0" if r % 2 == 0 else "MX", round((mx + s * SITE) * 1000), round((my + r * ROW) * 1000), "FIRM") for r, s in case["own_taps"]]
    else:
        o += [f"tapcell -halo_width_x 10 -halo_width_y 10 -distance {case.get('taps', 13)} -tapcell_master sky130_fd_sc_hd__tapvpwrvgnd_1 -endcap_master sky130_fd_sc_hd__decap_3"]
    o += pdn(case)
    o += layer_rc() if case.get("rc", "real") == "real" else []
    o += [wire_rc(case), "set_wire_rc -clock -layers {met1 met2 met3 met4 met5}", "set_routing_layers -signal met1-met5 -clock met1-met5", "set_global_routing_layer_adjustment * 0.3", "set_global_routing_layer_adjustment met1-met5 0", "set_macro_extension 0"]
    for inst, (x, y, r) in (case.get("fixed") or {}).items():
        o += [PUT.format(inst, r, round(1000 * (mx + x)), round(1000 * (my + y)), "FIRM")]
    if case.get("fixed") or case.get("dont_touch"):
        o += ["set_dont_touch {" + " ".join([*(case.get("fixed") or {}), *case.get("dont_touch", [])]) + "}"]
    o += ['set area 0; foreach i [$block getInsts] { set m [$i getMaster]; set area [expr $area + double([$m getWidth]) * [$m getHeight]] }; set ca [$block getCoreArea]',
          'set rows 0; foreach r [$block getRows] { set b [$r getBBox]; set rows [expr $rows + double([$b xMax] - [$b xMin]) * ([$b yMax] - [$b yMin])] }', 'set full [expr $area / $rows]', 'puts "M full $full"', 'puts "M core [expr $rows / 1e6]"',
          'set die [$block getDieArea]; puts "M die [expr [$die xMax] / 1000.0] [expr [$die yMax] / 1000.0]"']
    o += [f"set density {case['density']}" if "density" in case else f"set density [expr min(0.98, $full + {case.get('spread', 0.1)})]"]
    pads = f"-pad_right {case.get('pad', 0)} -pad_left {case.get('pad', 0)} -init_wirelength_coef {case.get('wl_coef', 0.25)}" + case.get("gpl_args", "")
    if case.get("pins"):
        for n, (x, y, layer, *wh) in case["pins"].items():
            pw, ph = wh or ((0.28, 0.7) if layer == "met2" else (0.7, 0.6))
            o += [f"place_pin -pin_name {{{n}}} -layer {layer} -location {{{x:.3f} {y:.3f}}} -pin_size {{{pw} {ph}}}"]
    elif "coords" not in case:
        o += [f"global_placement -density $density -skip_io {pads}", "set_pin_thick_multiplier -hor_multiplier 2 -ver_multiplier 2", "place_pins -hor_layers met3 -ver_layers met2" + case.get("pin_args", "") + "".join(f" -exclude {x}" for x in case.get("pins_avoid", []))]
    legal = ["detailed_placement -max_displacement {500 100}", *(["improve_placement"] * int(case.get("improve", 0))), "optimize_mirroring", "check_placement -verbose"]
    if "keepout" in case:                                      # 这一块地方别的单元不许进。检查的时候要拿掉：不然它说钉在里面的单元不在行里
        legal = ["set kb [odb::dbBlockage_create $block " + " ".join(str(round(1000 * v)) for v in case["keepout"]) + "]", *legal[:-1], "odb::dbBlockage_destroy $kb", legal[-1]]
        hk = {**hk, "before_gpl": hk.get("before_gpl", "") + "; " + legal[0], "after_gpl": "odb::dbBlockage_destroy $kb; " + hk.get("after_gpl", "")}
    if "coords" in case:                                        # 坐标全部由我们给，工具一个也不摆
        o += [PUT.format(i, r, round((mx + s * SITE) * 1000), round((my + y * ROW) * 1000), "PLACED") for i, (s, y, r) in case["coords"].items()]
        o += ["check_placement -verbose", "set_propagated_clock [all_clocks]" if case.get("cts") == "own" else "", "estimate_parasitics -placement"]
        if case.get("upto") == "repair":
            o += [*measure("before")]
            o += [f"repair_design -verbose -slew_margin {case.get('slew_margin', 0)} -cap_margin {case.get('cap_margin', 0)}"] if "design" in case["repair"] else []
            o += [f"repair_timing -verbose -setup -setup_margin {case.get('setup_margin', 0.05)} -max_buffer_percent 50"] if "setup" in case["repair"] else []
            o += [f"repair_timing -verbose -hold -setup_margin {case.get('setup_margin', 0.05)} -hold_margin {case.get('hold_margin', 0.1)} -max_buffer_percent 50"] if "hold" in case["repair"] else []
            lines = ["global_route -congestion_iterations 20 -allow_congestion", *layer_rc(), "estimate_parasitics -global_routing"] if case.get("by_routes") else ["estimate_parasitics -placement"]      # by_routes：照全局布线走的路估，慢一点，准得多
            return [x for x in [*o, *lines, *case.get("ask", []), *measure("after"), "write_db placed.odb", "write_def placed.def", "write_verilog placed.v", "exit"] if x]
        if case.get("repair_design"):
            o += [f"repair_design -verbose -slew_margin {case.get('slew_margin', 0)} -cap_margin {case.get('cap_margin', 0)}", *legal, "estimate_parasitics -placement"]
    else:
        o += [hk.get("before_gpl", ""), "unset_propagated_clock [all_clocks]"]
        o += [f"global_placement -density $density {'-timing_driven ' if case.get('timing_driven') else ''}{'-routability_driven ' if case.get('routability', True) else ''}{'-disable_pin_density_adjust ' if case.get('pins_spread', True) is False else ''}{pads}", "estimate_parasitics -placement", hk.get("after_gpl", "")]
        if case.get("upto") == "gpl":                           # 只要一份草稿
            return [x for x in [*o, "detailed_placement -max_displacement {500 100}", "optimize_mirroring", "write_db placed.odb", "write_def placed.def", "write_verilog placed.v", "exit"] if x]
        o += ["remove_buffers"] if case.get("unbuffer") else []
        if case.get("ports", True):
            o += ["buffer_ports -inputs -buffer_cell sky130_fd_sc_hd__buf_2", "buffer_ports -outputs -buffer_cell sky130_fd_sc_hd__buf_2"]
        o += [f"repair_design -verbose -slew_margin {case.get('slew_margin', 50)} -cap_margin {case.get('cap_margin', 50)}" + case.get("rd_args", ""), "repair_tie_fanout sky130_fd_sc_hd__conb_1/LO", "repair_tie_fanout sky130_fd_sc_hd__conb_1/HI"]
        o += legal + ["estimate_parasitics -placement", hk.get("after_dpl", "")]
    if case.get("cts", "tool") == "tool":
        o += [f"clock_tree_synthesis -buf_list {{{case.get('cts_bufs', 'sky130_fd_sc_hd__clkbuf_1 sky130_fd_sc_hd__clkbuf_2 sky130_fd_sc_hd__clkbuf_4 sky130_fd_sc_hd__clkbuf_8 sky130_fd_sc_hd__clkbuf_16')}}} -root_buf {case.get('cts_root', 'sky130_fd_sc_hd__clkbuf_16')} "
              + case.get("cts_args", "-sink_clustering_enable -apply_ndr half"), "set_propagated_clock [all_clocks]", "estimate_parasitics -placement", "repair_clock_nets", *legal]
    else:
        o += ["set_propagated_clock [all_clocks]"]
    o += ["estimate_parasitics -placement", hk.get("after_cts", ""), *measure("cts")]
    fix = [f"repair_timing -verbose -setup -setup_margin {case.get('setup_margin', 0.05)} -max_buffer_percent 50" + case.get("setup_args", ""),
           f"repair_timing -verbose -hold -setup_margin {case.get('setup_margin', 0.05)} -hold_margin {case.get('hold_margin', 0.1)} -max_buffer_percent 50"]
    fix = fix[::-1] if case.get("hold_first") else fix
    if case.get("repair_timing", True):
        o += [*(fix if case.get("early_hold", True) else fix[:1]), *legal, "estimate_parasitics -placement"]
    o += [hk.get("before_route", ""), *measure("placed")]
    grt = f"global_route -congestion_iterations {case.get('grt_iters', 50)} -verbose{' -allow_congestion' if case.get('allow_congestion') else ''}"
    for _ in range(int(case.get("post_grt", 0))):                                   # 照全局布线走的路再修一遍 setup 和 hold，重新摆合法，再布一遍：LibreLane 的 rsz_timing_postgrt.tcl 做的就是这件事
        edge = ["repair_design -verbose -slew_margin 20 -cap_margin 20"] if case.get("post_design") is True else []       # LibreLane 的 RUN_POST_GRT_DESIGN_REPAIR，默认不开
        o += [grt, "set_propagated_clock [all_clocks]", "estimate_parasitics -global_routing", *edge, *fix, *legal]
    if case.get("post_design") == "last":                      # 修时序会拆缓冲器、挪单元，把修好的边沿又弄慢：最后再修一遍边沿
        o += [grt, "set_propagated_clock [all_clocks]", "estimate_parasitics -global_routing", "puts {=== slew before}", "report_check_types -max_slew -violators", "repair_design -verbose -slew_margin 20 -cap_margin 20", "estimate_parasitics -global_routing",
              "puts {=== slew after}", "report_check_types -max_slew -violators", *legal]
    o += [grt, hk.get("before_ant", ""),
          # 工具插二极管的时候会把所有单元重新摆合法，我们的坐标就毁了：坐标由我们给的，只许它换层，二极管自己放
          "repair_antennas -jumper_only -iterations 3 -ratio_margin 10" if "coords" in case else
          # 很挤的时候，它插完二极管再局部重布会报“太挤”而退出，哪怕前面说过允许：接住，整个重布一遍，剩下的天线留到细布线以后修
          "if {[catch {repair_antennas sky130_fd_sc_hd__diode_2 -iterations 3 -ratio_margin 10} e]} { puts \"M antskip 1\"; " + grt + " }", "check_placement -verbose", *layer_rc(), "source core.sdc", "set_propagated_clock [all_clocks]", "estimate_parasitics -global_routing", *measure("grt")]                     # 不管前面按什么估，最后都用同一把准的尺子量
    o += ["report_design_area", "report_clock_skew", "puts {=== slew}", "report_check_types -max_slew -max_capacitance -violators", "puts {=== end}", "report_power -corner tt", "write_db placed.odb", "write_def placed.def", "write_verilog placed.v", "exit"]
    return [x for x in o if x]


def route_script(case: dict) -> list[str]:
    o = ["define_corners " + " ".join(CORNERS)] + [f"read_liberty -corner {c} {lib(c)}" for c in CORNERS] + [f"read_liberty -corner {c} {x['lib']}" for x in case.get("macros", []) for c in CORNERS]
    again = case.get("again")                                  # 细布线已经做完（routed0.odb），只补后面的天线
    o += [f"read_db {'routed0' if again else 'placed'}.odb", "source core.sdc", "set_propagated_clock [all_clocks]", "set block [ord::get_db_block]"]
    o += ["set_routing_layers -signal met1-met5 -clock met1-met5", "set_global_routing_layer_adjustment * 0.3", "set_global_routing_layer_adjustment met1-met5 0", "set_macro_extension 0"]
    if case.get("reroute") and not again:
        o += [f"global_route -congestion_iterations {case.get('grt_iters', 50)} -verbose{' -allow_congestion' if case.get('allow_congestion') else ''}"]
    o += [] if again else [f"detailed_route -droute_end_iter {case.get('iters', 64)} -or_seed -1 -verbose 1 -output_drc drc.rpt -drc_report_iter_step 3", "write_db routed0.odb"]
    # 补天线：先把所有单元钉住，工具插二极管的时候只许动二极管；插完核对，谁也没有挪。不钉的话，插 32 个二极管会推着别的单元一起挪，布好的线又冒出四千多处冲突（量过）。
    # 线已经布好，天线是照真的线算的，不留那 10% 的余量：很挤的行里多插一个二极管，就多一处接不出来。每一方都这样做
    fix = case.get("diodes_fix", True)
    o += ["foreach i [$block getInsts] { set was([$i getName]) [$i getLocation]; $i setPlacementStatus FIRM }"] if fix else []
    o += ["set k 0", "while {$k < 5} {", f"  set n [repair_antennas sky130_fd_sc_hd__diode_2 -ratio_margin {0 if fix else 10}]", "  if {!$n} break", "  detailed_route -droute_end_iter 64 -or_seed 42 -verbose 1 -output_drc drc.rpt", "  incr k", "}"]
    o += ["foreach i [$block getInsts] { set x [$i getName]; if {[info exists was($x)] && $was($x) ne [$i getLocation]} { error \"$x 被挪动了\" } }"] if fix else []
    o += ["check_antennas -report_file antenna.rpt"]
    o += [f"filler_placement {{{FILL}}}", "global_connect", "check_placement -verbose", "write_def out.def", "write_db out.odb", "write_verilog -remove_cells {sky130_fd_sc_hd__tapvpwrvgnd_1 " + FILL + "} out.v", "write_verilog -include_pwr_gnd pg.v", 'puts "M routed 1"', "exit"]
    return o


def rcx_script(case: dict, kind: str) -> list[str]:
    return lefs(kind) + [f"read_lef {x['lef']}" for x in case.get("macros", [])] + ["read_def out.def", "define_process_corner -ext_model_index 0 X", f"extract_parasitics -ext_model_file {pnr.pdk() / f'libs.tech/librelane/rules.openrcx.sky130A.{kind}.calibre'} -lef_res", f"write_spef {kind}.spef", "exit"]


def sta_script(case: dict, wire: str, c: str) -> list[str]:
    o = [f"read_liberty {lib(c)}"] + [f"read_liberty {x['lib']}" for x in case.get("macros", [])] + ["read_verilog out.v", f"link_design {case.get('top', 'rv32_top')}", "source core.sdc", "set_propagated_clock [all_clocks]", f"read_spef {wire}.spef"]
    o += [WORST, 'puts "M setup [worst -path_delay max]"', 'puts "M hold [worst -path_delay min]"', 'puts "M r2r [worst -from [all_registers -clock_pins] -to [all_registers -data_pins] -path_delay max]"',
          "report_checks -path_delay max -format full_clock_expanded -fields {slew cap input net fanout} -digits 4", "report_checks -path_delay min -format full_clock_expanded -fields {slew cap input net fanout} -digits 4",
          'puts "=== slew"', "report_check_types -max_slew -max_capacitance -max_fanout -violators", 'puts "=== skew"', "report_clock_skew -setup", "report_clock_skew -hold", 'puts "=== power"', "report_power -digits 6", "exit"]
    return [x for x in o if x]


# ───────────────────────── 运行 ─────────────────────────
def folder(case: dict) -> Path:
    d = OUT / case["name"]
    d.mkdir(parents=True, exist_ok=True)
    return d


def nums(text: str) -> dict:
    out = {}
    text = text.replace("\0", "")
    for k, v in re.findall(r"^M (\S+) (.+)$", text, re.M):
        try:
            x = [float(t) for t in v.split()]
            out[k] = x[0] if len(x) == 1 else x
        except ValueError:
            pass
    return out


def errors(text: str) -> str:
    return "；".join([x for x in text.split("\n") if "[ERROR" in x or x.startswith("Error")][:3])[:400]


def count_cells(d: Path, v: str) -> dict:
    """数网表里的单元：几个、多少面积、各是哪一类。井抽头算在内，填充和行尾的去耦电容不算，和 LibreLane 报的一样。"""
    w = {k: v for k, v in pnr.widths().items() if not re.search(r"__(fill|decap)_", k)}
    cells: dict[str, int] = {}
    for t in re.findall(r"^\s*(sky130_\w+) ", (d / v).read_text(encoding="utf-8"), re.M):
        cells[t] = cells.get(t, 0) + 1
    std = {k: n for k, n in cells.items() if k in w}
    a = lambda pat: round(sum(n * w[k] for k, n in std.items() if re.search(pat, k)) * SITE * ROW)
    return {"cells": sum(std.values()), "area": round(sum(n * w[k] for k, n in std.items()) * SITE * ROW), "ff": a(r"__(e?df|dl[xc]|sdf)"), "clkbuf": a(r"__clk(buf|inv)"), "buf": a(r"__buf_"), "dly": a(r"__dly"), "types": std}


def place(case: dict, threads: int = 2) -> dict:
    d = folder(case)
    (d / "net.v").write_text(Path(case["net"]).read_text(encoding="utf-8"), encoding="utf-8")
    (d / "core.sdc").write_text(sdc(case), encoding="utf-8")
    (d / "place.sdc").write_text(sdc({**case, "period": case.get("period", 20.0) * (1 - case.get("push", 0))}), encoding="utf-8")
    (d / "case.json").write_text(json.dumps({k: v for k, v in case.items()}, default=str), encoding="utf-8")
    (d / "place.tcl").write_text("\n".join(place_script(case)) + "\n", encoding="utf-8")
    (d / "placed.odb").unlink(missing_ok=True)
    rc = pnr.openroad(d, "place.tcl", "place.log", threads)
    text = (d / "place.log").read_text(encoding="utf-8", errors="replace")
    r = {"name": case["name"], "period": case.get("period", 20.0), **nums(text)}
    if rc or not (d / "placed.v").exists():
        r["error"] = errors(text) or text[-300:]
    else:
        r["count"] = count_cells(d, "placed.v")
        r["slews"] = len(re.findall(r"\(VIOLATED\)", text.split("=== slew")[-1].split("=== end")[0]))
        m = re.search(r"^Total\s+\S+e\S+\s+\S+e\S+\s+\S+e\S+\s+(\S+e\S+)", text, re.M)
        r["power"] = 1000 * float(m[1]) if m else None
        m = re.findall(r"^Total\s+\d+\s+\d+\s+([\d.]+)%\s+\d+ /\s*\d+ /\s*(\d+)", text, re.M)
        r["grt_use"], r["overflow"] = (float(m[-1][0]), int(m[-1][1])) if m else (None, None)
        r["wire_est"] = round(float((re.findall(r"HPWL after\s+([\d.]+)", text) or re.findall(r"Final HPWL \(um\): ([\d.]+)", text) or ["0"])[-1]))
    (d / "place.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    return r


def sta_one(d: Path, case: dict, wire: str, c: str) -> dict:
    name = f"sta_{wire}_{c}"
    (d / f"{name}.tcl").write_text("\n".join(sta_script(case, wire, c)) + "\n", encoding="utf-8")
    import judge                                               # 功耗要用同一个版本的 OpenSTA 算，两个版本差得很多（见 power.py）
    p = subprocess.run([str(judge.STA if judge.STA.exists() else VENV / "bin/sta"), "-exit", "-no_splash", f"{name}.tcl"], cwd=d, env=native_env(2), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    text = p.stdout + p.stderr
    (d / f"{name}.log").write_text(text, encoding="utf-8")
    r = nums(text)
    m = re.search(r"^Total\s+(\S+e\S+)\s+(\S+e\S+)\s+(\S+e\S+)\s+(\S+e\S+)", text.split("=== power")[-1], re.M)
    if "setup" not in r or not m:
        raise RuntimeError(f"{d.name} {name}：" + text[-400:])
    parts = {k.lower(): 1000 * float(v) for k, v in re.findall(r"^(Sequential|Combinational|Clock|Macro|Pad)\s+\S+\s+\S+\s+\S+\s+(\S+)", text.split("=== power")[-1], re.M)}
    sk = [float(x) for x in re.findall(r"^\s*(-?[\d.]+) (?:setup|hold) skew", text, re.M)]
    return {"setup": r["setup"], "hold": r["hold"], "r2r": r.get("r2r"), "power": 1000 * float(m[4]), "parts": parts, "skew": sk, "slew": len(re.findall(r"^\S+/\S+ .*\(VIOLATED\)", text, re.M))}


def timing(d: Path, case: dict, corners=NINE) -> dict:
    return {f"{w}_{c}": sta_one(d, case, w, c) for w, c in corners}


PASSES = 64                                                    # 哪一方都一样，也就是 LibreLane 的默认（DRT_OPT_ITERS）。起先这里写的是 30，那是我们自己定的：四份版图停在只剩几处的地方，才发现又少给了工具一样东西


def patient(d: Path, threads: int, limit: int, look: int = 7, most: int = 8000) -> str:
    """跑布线，不值得再等的停下来。前三遍冲突不怎么减，第四遍才开始认真拆，所以不能太早停：第 7 遍还有 8,000 处以上，或者走完 PASSES 遍还没有降到 0，才停。
    返回空的字符串，或者为什么停下来。停下来的只能说“停在第几遍、还剩几处”，不能说它永远布不通。"""
    import time
    with open(d / "route.log", "w", encoding="utf-8") as f:
        p = subprocess.Popen(["openroad", "-exit", "-no_splash", "-threads", str(threads), "route.tcl"], cwd=d, env=native_env(threads), stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT)
        t0 = time.time()
        while p.poll() is None:
            time.sleep(5)
            n = [int(x) for x in re.findall(r"Completing 100% with (\d+) violations", (d / "route.log").read_text(encoding="utf-8", errors="replace"))]
            first = n[:n.index(0) + 1] if 0 in n else n        # 降到 0 以后的那些遍是补天线，另算
            why = f"细布线第 {look} 遍还有 {n[look - 1]:,} 处冲突，停下来了" if len(first) >= look and n[look - 1] > most else f"细布线走完 {PASSES} 遍还有 {n[PASSES - 1]:,} 处冲突" if len(first) >= PASSES and n[PASSES - 1] else f"细布线超过 {limit / 3600:.0f} 小时" if time.time() - t0 > limit else ""
            if why:
                p.kill()
                p.wait()
                return why
    return ""


def route(case: dict, threads: int = 2, limit: int = 4 * 3600) -> dict:
    d = folder(case)
    for x in ("out.def", "out.v", "drc.rpt", *(f"{w}.spef" for w in ("nom", "min", "max"))):
        (d / x).unlink(missing_ok=True)
    (d / "route.tcl").write_text("\n".join(route_script(case)) + "\n", encoding="utf-8")
    if case.get("again") and not (d / "route0.log").exists():      # 细布线一遍一遍的记录留着
        (d / "route.log").replace(d / "route0.log")
    hopeless = patient(d, threads, limit)
    text = (d / "route.log").read_text(encoding="utf-8", errors="replace")
    r = json.loads((d / "place.json").read_text(encoding="utf-8")) if (d / "place.json").exists() else {"name": case["name"]}
    if not (d / "out.v").exists():
        r["error"] = hopeless or errors(text) or text[-300:]
        return r
    return finish(case, r)


def finish(case: dict, r: dict | None = None) -> dict:
    """布线做完以后：提取、算时序、数线长。改了约束或者只想重算时，单独运行这一段。"""
    d = folder(case)
    r = r or json.loads((d / "place.json").read_text(encoding="utf-8"))
    for w in ("nom", "min", "max"):
        (d / f"rcx_{w}.tcl").write_text("\n".join(rcx_script(case, w)) + "\n", encoding="utf-8")
        if not (d / f"{w}.spef").exists():
            pnr.openroad(d, f"rcx_{w}.tcl", f"rcx_{w}.log", 2)
    r["corners"] = timing(d, case)
    r["count"] = count_cells(d, "pg.v")
    net, layers, vias = pnr.wires(d)
    drc = (d / "drc.rpt").read_text(encoding="utf-8").count("violation type") if (d / "drc.rpt").exists() else 0
    ant = re.findall(r"^\[INFO ANT-0002\] Found (\d+) net violations", (d / "route.log").read_text(encoding="utf-8", errors="replace"), re.M)
    r |= {"wire": round(sum(net.values())), "vias": vias, "layers": {k: round(v) for k, v in sorted(layers.items())}, "route_drc": drc, "antenna": int(ant[-1]) if ant else None}
    r["setup"], r["hold"] = min(x["setup"] for x in r["corners"].values()), min(x["hold"] for x in r["corners"].values())
    r["mw"] = r["corners"]["nom_tt"]["power"]
    r["util"] = (r["count"]["area"]) / r["core"]
    (d / "route.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    return r


def signoff(case: dict) -> dict:
    d = folder(case)
    (d / "run.tcl").write_text(f"link_design {case.get('top', 'rv32_top')}\nadd_pdn_connect -grid g -layers {{met1 met4}}\n", encoding="utf-8")
    macros = case.get("macros", [])
    s = S.check(str(d), more_lef=[x["lef"] for x in macros], more_gds=[x["gds"] for x in macros], more_spice=[x["spice"] for x in macros], hollow=tuple(Path(x["lef"]).stem for x in macros))
    # hollow：KLayout 的两套规则不看宏的里面。存储阵列是另一套画法，按标准单元的规则查要报一堆；Magic、对照的版图和 LVS 仍然看整颗芯片
    r = json.loads((d / "route.json").read_text(encoding="utf-8")) | {"magic_drc": s["drc"], "why": s["why"], "lvs": s["lvs"], "devices": s["devices"]}
    (d / "route.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    return r


def ask(name: str, *tcl: str) -> str:
    """打开一次做过的摆放，估好线，再问几句话（Tcl）。看时序报告用。"""
    d = OUT / name
    o = ["define_corners " + " ".join(CORNERS)] + [f"read_liberty -corner {c} {lib(c)}" for c in CORNERS]
    o += ["read_db placed.odb", "source core.sdc", "set_propagated_clock [all_clocks]", "set block [ord::get_db_block]", *layer_rc(), wire_rc(json.loads((d / "case.json").read_text(encoding="utf-8"))), "set_wire_rc -clock -layers {met1 met2 met3 met4 met5}", "estimate_parasitics -placement", *tcl, "exit"]
    (d / "ask.tcl").write_text("\n".join(o) + "\n", encoding="utf-8")
    pnr.openroad(d, "ask.tcl", "ask.log", 1)
    text = (d / "ask.log").read_text(encoding="utf-8", errors="replace")
    return text[text.rfind("[INFO ODB") if "[INFO ODB" in text else 0:]


HEAD = f"{'':<22}{'周期':>4}{'单元':>7}{'单元面积':>7}{'核心':>8}{'占':>4}{'线长 mm':>7}{'setup':>8}{'hold':>7}{'mW':>7}  检查"


def low(r: dict, what: str) -> float:
    """估计值里三个 corner 最差的那一个。只看 ff 的 hold 不够：门控单元多了以后，时钟到达的先后在 ss 下能差到 1.5 ns，hold 最差的是 ss。"""
    return min((r[f"grt.{what}.{c}"] for c in ("tt", "ss", "ff") if f"grt.{what}.{c}" in r), default=0.0)


def line(r: dict) -> str:
    if "error" in r:
        return f"{r['name']:<24} 没有做成：{r['error'][:220]}"
    c = r["count"]
    a = f"{r['name']:<24}{r.get('period', 0):>5.1f}{c['cells']:>9,}{c['area']:>10,}{r['core']:>10,.0f}{100 * c['area'] / r['core']:>5.0f}%"
    if "corners" not in r:
        return a + f"{r.get('wire_est', 0) / 1000:>8.0f}{low(r, 'setup'):>+9.2f}{low(r, 'hold'):>+7.3f}{r.get('power') or 0:>8.2f}  （估计；边沿和电容超限 {r.get('slews')}，走线用掉 {r.get('grt_use') or 0:.0f}%，超 {r.get('overflow')}）"
    bad = [k for k, v in (("布线", r["route_drc"]), ("天线", r["antenna"]), ("DRC", r.get("magic_drc")), ("LVS", 0 if r.get("lvs", True) else 1), ("setup", r["setup"] < 0), ("hold", r["hold"] < 0)) if v]
    return a + f"{r['wire'] / 1000:>8.0f}{r['setup']:>+9.2f}{r['hold']:>+7.3f}{r['mw']:>8.2f}  " + ("★ " + "、".join(bad) if bad else "全过" if "lvs" in r else "时序过，还没有查 DRC、LVS")

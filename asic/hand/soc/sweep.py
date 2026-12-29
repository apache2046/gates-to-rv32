"""工具这一边，扫一遍：许多份网表，许多种摆放的设置，每一种只跑到 global routing，用估计的线算时序。最好的几个再交给完整的流程去证实。

    python3 sweep.py run 计划名          跑一个计划（下面 PLANS 里）；做过的不重做
    python3 sweep.py table [正则]        做过的，按核心面积排
    python3 sweep.py antenna 名字 …      细布线已经降到 0，只补天线，再把后面的检查重做一遍
    python3 sweep.py route 名字 …        把其中几个做到底：细布线、提取、九个 corner、DRC、LVS，结果在 build/routed.jsonl（-tN：布线用几个线程）
结果一行一个，存在 build/sweep.jsonl。书里引用的那几百次，去掉坐标以后留在 data/sweep.json.gz，table 把两份合起来列。
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import os
import re
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import flow as F  # noqa: E402
import nets  # noqa: E402

OUT = HERE / "build" / "sweep.jsonl"
_lock = threading.Lock()


def short(k: dict) -> str:
    """设置写成一个名字。"""
    ab = {"period": "T", "util": "u", "slew_margin": "s", "cap_margin": "c", "hold_margin": "h", "setup_margin": "S", "timing_driven": "td", "fanout": "f", "max_tran": "tr", "ports": "p", "aspect": "a", "density": "d", "improve": "im", "allow_congestion": "ac", "rc": "rc", "push": "P", "routability": "ro", "pins_spread": "ps"}
    return "_".join(f"{ab.get(a, a)}{('%g' % v) if not isinstance(v, str) else re.sub('[^A-Za-z0-9]+', '', v)[-24:]}" for a, v in k.items())


def todo(net: str, **k) -> dict:
    return {"name": f"sw_{net.replace(':', '-')}_{short(k)}".rstrip("_"), "netname": net, **k}


def plan_rc() -> list[dict]:
    """估线用的电容：LEF 里的（流程默认），LEF 加 50% 余地（asic/gds 的办法），实测的。"""
    out = []
    for n, u in (("ll_d4", 0.5), ("ll_a1_icg", 0.55)):
        out += [todo(n, util=u, rc=rc, slew_margin=s, cap_margin=s) for rc, s in (("lef", 20), ("lef", 50), ("real", 20), ("real", 0))]
    return out


def plan_rc2() -> list[dict]:
    """实测的电容，余地加到和 LEF 加 50% 剩下的超限一样多为止。"""
    return [todo(n, util=u, rc="real", slew_margin=s, cap_margin=s) for n, u in (("ll_d4", 0.5), ("ll_a1_icg", 0.55)) for s in (30, 40)]


BEST = {"slew_margin": 30, "cap_margin": 30}
LOOSE = {**BEST, "fanout": 24, "max_tran": 1.2, "hold_margin": 0.1}      # 边沿的上限放到 1.2 ns：库里写的是 1.5，0.75 是流程自己加的


def plan_nets() -> list[dict]:
    """同样的摆法，换网表。"""
    names = ["ll_a1_icg", "ll_a0_icg", "ll_a2_icg", "ll_a3_icg", "ll_d0_icg", "ll_d1_icg", "ll_d4_icg", "ll_a1", "my_area_1000_icg", "my_speed_5000_icg", "my_speed_3000_icg"]
    return [todo(n, util=0.55, push=0.1, **BEST) for n in names]


def plan_dense() -> list[dict]:
    """能挤到多满：最小的网表，占几成。"""
    return [todo("ll_a1_icg", util=u, push=0.1, **BEST) for u in (0.6, 0.65, 0.7)]


def plan_small() -> list[dict]:
    """20 ns，要最小：几份小网表，占得更满，时序留的余量也各试两档。"""
    out = []
    for n, us in (("ll_a2_icg", (0.58, 0.6)), ("ll_a1_icg", (0.58, 0.6)), ("ll_d1_icg", (0.58, 0.61)), ("ll_d0_icg", (0.58, 0.61)), ("ll_d4_icg", (0.6, 0.64))):
        out += [todo(n, util=u, push=p, **BEST, fanout=24) for u in us for p in (0.1, 0.2)]
    return out


def plan_small2() -> list[dict]:
    """接着 small 和 margins 里最好的往下走：扇出、边沿的上限放宽，hold 的余量减半，时序多留一点。"""
    out = []
    for n, us in (("ll_a1_icg", (0.6, 0.63)), ("ll_a2_icg", (0.6,)), ("ll_d1_icg", (0.6, 0.63)), ("ll_d4_icg", (0.65,))):
        out += [todo(n, util=u, push=p, **BEST, fanout=24, max_tran=1.2, hold_margin=0.05) for u in us for p in (0.2, 0.3)]
    return out


def plan_fast() -> list[dict]:
    """最高能跑多快：时间驱动的网表，松一点的占用。"""
    out = [todo(n, util=u, period=T, push=p, **BEST) for n, u in (("ll_d4_icg", 0.5), ("my_speed_3000_icg", 0.42), ("my_speed_1000_ks_icg", 0.42)) for T in (13.0, 12.0, 11.0) for p in (0.0, 0.15)]
    return out


def plan_packed() -> list[dict]:
    """挤到八九成满：摆放时不给单元多留地方。"""
    out = []
    for n in ("ll_a1_icg", "ll_a2_icg"):
        out += [todo(n, util=u, push=0.1, **BEST, fanout=24, routability=r, pins_spread=False) for u in (0.62, 0.66, 0.7) for r in (True, False)]
    return out


def plan_hand() -> list[dict]:
    """改过的 RTL，同样交给工具。"""
    return [todo("rtl:ll_a1", util=u, push=0.1, **BEST) for u in (0.55, 0.6, 0.65)] + [todo("rtl2:ll_a1", util=u, push=0.1, **BEST, fanout=24) for u in (0.55, 0.6, 0.65)]


# 时钟树的几种种法。默认的在每个门控单元后面再种一棵，又在树根串上十几个延迟单元去凑平
CTS = {"root": "-clk_nets clk -sink_clustering_enable -apply_ndr half",                                          # 只种到门控单元为止；门控单元要换大号的（网表名字加 _g4）
       "flat": "-clk_nets clk -no_insertion_delay -sink_clustering_enable -apply_ndr half",
       "quick": "-no_insertion_delay -sink_clustering_enable -apply_ndr half"}


def plan_cts() -> list[dict]:
    """换时钟树的种法：原来的 RTL 和改过的 RTL 各一份网表，每种都试。"""
    import hand
    a = [{**todo("ll_a1_icg_g4", util=0.63, push=0.3, **LOOSE), "cts_args": v, "name": f"cts4_a1_icg_{k}"} for k, v in CTS.items()]
    return [x for y in zip([{**todo("rtl_tool:ll_a2_g4", util=0.6, push=0.3, **LOOSE), "sdc": hand.latch_sdc(), "cts_args": v, "name": f"cts4_th_a2_{k}"} for k, v in CTS.items()], a) for x in y]


# 时钟树的种法定下来以后，三方用同一套设置：树只种到门控单元，门控单元用大号，hold 留 0.1，边沿瞄准 1.2，占用率从低往高找
FINAL = {**LOOSE, "cts_args": CTS["root"], "post_grt": 2}


def plan_post() -> list[dict]:
    """全局布线以后再修一遍，值不值：和 cts4_…_root 只差这一步。"""
    import hand
    return [{**todo("rtl_tool:ll_a2_g4", util=0.6, push=0.3, **FINAL), "sdc": hand.latch_sdc(), "name": "post2_th_a2"}, {**todo("ll_a1_icg_g4", util=0.63, push=0.3, **FINAL), "name": "post2_a1_icg"}]


def plan_small3() -> list[dict]:
    """原来的 RTL。"""
    return [{**todo(f"{n}_g4", util=u, push=0.3, **FINAL), "name": f"or_{n}_u{u:g}"} for u in (0.63, 0.67, 0.71) for n in ("ll_a1_icg", "ll_a2_icg", "ll_d1_icg")]


def plan_small4() -> list[dict]:
    """0.67 收得住、0.71 收不住：中间再分细一点。"""
    return [{**todo(f"{n}_g4", util=u, push=0.3, **FINAL), "name": f"or_{n}_u{u:g}"} for u in (0.69, 0.68, 0.7) for n in ("ll_a2_icg", "ll_a1_icg")]


def plan_third() -> list[dict]:
    """改过的 RTL：锁存器的寄存器堆、手工 ALU 的结构都写成 RTL，全部交给工具。"""
    import hand
    return [{**todo(f"rtl_tool:{n}_g4", util=u, push=0.3, **FINAL), "sdc": hand.latch_sdc(), "name": f"th_{n}_u{u:g}"} for u in (0.6, 0.65, 0.7, 0.75) for n in ("ll_a2", "ll_d1", "ll_a1")]


def plan_third2() -> list[dict]:
    """0.6 收得住、0.65 差一点：中间再分细。"""
    import hand
    return [{**todo(f"rtl_tool:{n}_g4", util=u, push=0.3, **FINAL), "sdc": hand.latch_sdc(), "name": f"th_{n}_u{u:g}"} for u in (0.63, 0.62, 0.64) for n in ("ll_a1", "ll_a2")]


# 种树时有一步“平衡延迟”，它顺着时钟线一路往下走；走进两个咬住的存储门就转起圈来，OpenROAD 一声不响地崩掉。
# 树本来就只种到写脉冲为止，所以种树以前先把存储门从写脉冲上拔下来，种完再插回去，核对一根不少
UNPLUG = {"after_dpl": "set cut {}; foreach i [$block getInsts] { if {[regexp {rf\\.[nq]_w[0-9]+_b[0-9]+$} [$i getName]]} { set t [$i findITerm A2]; lappend cut $t [$t getNet]; $t disconnect } }; puts \"M unplugged [expr {[llength $cut] / 2}]\"",
          "after_cts": "foreach {t n} $cut { $t connect $n }; set k 0; foreach {t n} $cut { if {[$t getNet] == $n} { incr k } }; if {$k != 1984} { error \"只插回了 $k 个，应当是 1984 个\" }; estimate_parasitics -placement"}


def plan_same() -> list[dict]:
    """手工的网表（部件都接进去了），摆放、时钟树、修时序全部交给工具：这样才看得出摆放本身值多少。"""
    import hand
    return [{**todo("rtl2+rf+alu+cnt:ll_a1_g4", util=u, push=0.3, **FINAL), "sdc": hand.rf_sdc(), "hooks": UNPLUG, "name": f"same_u{u:g}"} for u in (0.6, 0.55, 0.62, 0.58)]


def plan_same2() -> list[dict]:
    """手工的网表再给工具几种机会：不为走线让地方、不为脚多的单元让地方、周期少催一点；核心和手工的一样宽、只加高。"""
    import hand
    wide = {f"same_wide_r{r}": ((496 + 2 * hand.MX) * hand.SITE, (r + 2 * hand.MY) * hand.ROW) for r in (134, 126)}
    kind = {"ro": {"routability": False}, "ps": {"pins_spread": False}, "p15": {"push": 0.15}}
    return [{**todo("rtl2+rf+alu+cnt:ll_a1_g4", util=u, push=0.3, **FINAL), "sdc": hand.rf_sdc(), "hooks": UNPLUG, **v, "name": f"same_u{u:g}_{k}"} for u in (0.58, 0.61) for k, v in kind.items()] + [
        {**todo("rtl2+rf+alu+cnt:ll_a1_g4", push=0.3, **FINAL), "die": v, "sdc": hand.rf_sdc(), "hooks": UNPLUG, "name": k} for k, v in wide.items()]


def plan_block() -> list[dict]:
    """手工的网表，寄存器堆照手工的坐标钉成一块，其余的全部交给工具：分得清省下的地方来自那块阵列，还是来自全部的摆放。
    rows：核心多少行，宽度和手工的核一样。工具只能靠行数来收紧。"""
    return blocks("rtl2+rf+alu+cnt:ll_a1_g4", "block", 27500, (124, 116, 108, 102, 98, 96, 94, 92, 90, 88))


def plan_recipe() -> list[dict]:
    """给读者的做法：改过的 RTL 照常综合，一个单元也不点名，只有寄存器堆那一块用排好的阵列钉上去，其余的全部交给工具。"""
    return [c for n in ("ll_a2_g4", "ll_a1_g4") for c in blocks(f"rtl_tool+rf:{n}", f"recipe_{n[3:5]}", 28800, (102, 100, 98, 96, 94))]


def plan_order() -> list[dict]:
    """寄存器堆写成 RTL，次序用点名的单元留住，摆放仍然全部交给工具：只留住次序，值多少。"""
    import hand
    one = lambda n, u: {**todo(f"rtl_tool+ord:{n}_g4", util=u, push=0.3, **FINAL), "sdc": hand.rf_sdc(), "hooks": UNPLUG, "name": f"ord_{n[3:5]}_u{u:g}"}                       # noqa: E731
    # 细布线布得通的，全局布线都只用掉不到七成走线；到了 74% 就停在一两千处冲突上。所以每一方再往松里找几个点
    third = [{**todo(f"rtl_tool:ll_a2_g4", util=u, push=0.3, **FINAL), "sdc": hand.latch_sdc(), "name": f"th_ll_a2_u{u:g}"} for u in (0.55, 0.5, 0.52)]
    same = [{**todo("rtl2+rf+alu+cnt:ll_a1_g4", util=u, push=0.3, **FINAL), "sdc": hand.rf_sdc(), "hooks": UNPLUG, "name": f"same_u{u:g}"} for u in (0.5, 0.52, 0.45, 0.47)]
    return [one("ll_a2", 0.55), third[0], same[0], one("ll_a2", 0.5), third[1], same[1], one("ll_a1", 0.55), one("ll_a2", 0.52), third[2], *same[2:]]


def roomy(case: dict) -> dict:
    """脚多的单元左右各空一格，a222oi_1 空两格。手工的核布线卡在这里，工具挤得满的那几颗也一样：
    第 15 遍还剩的冲突，大多贴着六七只脚的单元。手工那一边用了这一招，工具这一边也要有。"""
    import cellnet as C
    many = [s for s in C.INS if s in C.OUTS and len(C.INS[s]) + len(C.OUTS[s]) >= 6 and not s.startswith(("df", "sdf", "edf", "dl", "sdl", "mux", "fa", "ha", "maj")) and s != "a222oi_1"]
    pad = lambda cells, n: "set_placement_padding -masters {" + " ".join(f"sky130_fd_sc_hd__{s}" for s in cells) + f"}} -left {n} -right {n}"            # noqa: E731
    hooks = case.get("hooks", {})
    return {**case, "name": case["name"] + "_pad", "hooks": {**hooks, "before_gpl": pad(sorted(many), 1) + "; " + pad(["a222oi_1"], 2) + "; " + hooks.get("before_gpl", "")}}


def plan_padded() -> list[dict]:
    """每一方卡住的那一格，加上这一招再试。"""
    every = {c["name"]: c for f in (plan_small3, plan_small4, plan_third2, plan_third, plan_same, plan_block, plan_recipe) for c in f()}
    return [roomy(every[n]) for n in ("block_r96", "recipe_a2_r98", "or_ll_a2_icg_u0.68", "th_ll_a2_u0.62", "same_u0.58", "or_ll_a2_icg_u0.7", "block_r98", "recipe_a2_r100", "same_u0.55", "th_ll_a2_u0.6")]


def plan_nowide() -> list[dict]:
    """另一个办法：综合时就不许用脚最挤的两种单元（a22oi、a222oi）。"""
    import hand
    out = [{**todo(f"rtl_tool:ll_a2_nw_g4", util=u, push=0.3, **FINAL), "sdc": hand.latch_sdc(), "name": f"th_nw_u{u:g}"} for u in (0.55, 0.58, 0.6)]
    out += blocks("rtl_tool+rf:ll_a2_nw_g4", "recipe_nw", 28800, (102, 98, 100, 96))
    return out + [{**todo("ll_a2_icg_nw_g4", util=u, push=0.3, **FINAL), "name": f"or_nw_u{u:g}"} for u in (0.68, 0.7)]


def plan_edge() -> list[dict]:
    """钉住阵列的那一颗，边沿改回瞄准 0.75、再收紧到 0.5：慢过 1.5 ns 的脚会不会消失，要付多少面积。"""
    c = next(c for c in plan_block() if c["name"] == "block_r102")
    return [{**c, "max_tran": v, "name": f"block_r102_tr{v:g}"} for v in (0.75, 0.5)] + [{**c, "post_design": True, "name": "block_r102_rd"}, {**c, "first": "ss", "name": "block_r102_ss"}, {**c, "post_design": "last", "name": "block_r102_last"}, {**c, "first": "ss", "post_design": "last", "name": "block_r102_sslast"}]


# 只给工具一句提示：寄存器堆的单元都放在核心顶上这一条里，里面怎样摆还是它自己定。这一条填到六成：工具给脚多的单元另外留地方，填到八成它说放不下
FENCE = {**UNPLUG, "before_gpl": "set c [$block getCoreArea]; set mine {}; set a 0; foreach i [$block getInsts] { if {[string match {*u_regs.rf.*} [$i getName]]} { lappend mine $i; set m [$i getMaster]; set a [expr {$a + double([$m getWidth]) * [$m getHeight]}] } }; "
         "set w [expr {[$c xMax] - [$c xMin]}]; set h [expr {int(ceil($a / 0.6 / $w / 5440)) * 5440}]; set r [odb::dbRegion_create $block rf_region]; odb::dbBox_create $r [$c xMin] [expr {[$c yMax] - $h}] [$c xMax] [$c yMax]; "
         "set g [odb::dbGroup_create $r rf_group]; foreach i $mine { $g addInst $i }; puts \"M fence [llength $mine] $w $h\""}


def plan_strobe(which: str = "ord") -> list[dict]:
    """存储由工具摆的两份网表，写脉冲后面各加一个 buf_8：工具不修时钟来的线，缺了它，边沿慢到 1.5 ns，前面试过的点都吃了亏。
    改过的 RTL 用的是工艺库的锁存器，那一份从一开始就带着 clkbuf_8，不用再加。"""
    import hand
    k = {"push": 0.3, **FINAL}
    more = {"sdc": hand.rf_sdc(out="s_w"), "hooks": UNPLUG}
    a = [{**todo("rtl_tool+ord+sb:ll_a2_g4", util=u, **k), **more, "name": f"ordb_u{u:g}"} for u in (0.55, 0.52, 0.5, 0.57, 0.6, 0.65, 0.7, 0.8)]
    b = [{**todo("rtl2+rf+alu+cnt+sb:ll_a1_g4", util=u, **k), **more, "name": f"sameb_u{u:g}"} for u in (0.6, 0.7, 0.8, 0.65, 0.55, 0.5, 0.57, 0.53)]
    # “照着做”的那份网表，只是不钉：钉住阵列值多少，和它比最直接。周期催短三成，它越修线越多（走线 82%、90%、100%、105%），所以少催一点也各试一次
    c = [{**todo("rtl_tool+rf+sb:ll_a2_g4", util=u, **{**k, "push": q}), **more, "name": f"free_u{u:g}" + ("" if q == 0.3 else f"_P{q:g}")} for u, q in ((0.55, 0.15), (0.55, 0.05), (0.5, 0.15), (0.5, 0.3), (0.55, 0.3), (0.6, 0.15), (0.45, 0.3))]
    d = [{**todo(n, util=u, **k), **more, "hooks": FENCE, "name": f"hint_{q}_u{u:g}"} for q, n in (("same", "rtl2+rf+alu+cnt+sb:ll_a1_g4"), ("free", "rtl_tool+rf+sb:ll_a2_g4")) for u in (0.6, 0.55, 0.65)]
    return {"ord": a, "same": b, "free": c, "hint": d}[which]


def plan_gentle() -> list[dict]:
    """周期只催短 15%。三成是早先挑的，后来时钟树、修时序都换过，没有回头再试；不钉的那份网表催三成越修越乱，才想起来：
    催得轻，每一方的线都少。每一方再挑一个走线用掉不超过六成七的去布线，布得完的就是成绩单上的数。"""
    import hand
    k = {"push": 0.15, **FINAL}
    th = lambda u: {**todo("rtl_tool:ll_a2_g4", util=u, **k), "sdc": hand.latch_sdc(), "name": f"th_ll_a2_u{u:g}_P0.15"}                                                       # noqa: E731
    sb = lambda u: {**todo("rtl2+rf+alu+cnt+sb:ll_a1_g4", util=u, **k), "sdc": hand.rf_sdc(out="s_w"), "hooks": UNPLUG, "name": f"sameb_u{u:g}_P0.15"}                                    # noqa: E731
    og = lambda u: {**todo("ll_a2_icg_g4", util=u, **k), "name": f"or_ll_a2_icg_u{u:g}_P0.15"}                                                                                 # noqa: E731
    pin = [{**c, "push": 0.15, "name": c["name"] + "_P0.15"} for c in [*blocks("rtl_tool+rf:ll_a2_g4", "recipe_a2", 28800, (98, 96, 100, 102)), *blocks("rtl2+rf+alu+cnt:ll_a1_g4", "block", 27500, (96, 94, 98))]]
    return [th(0.55), sb(0.55), th(0.6), sb(0.6), og(0.67), og(0.7), *(pin[i] for i in (0, 4, 1, 5, 2, 6)), og(0.69), th(0.54), pin[3], og(0.68), th(0.53)]


def plan_hier(rowset: tuple = (94, 92, 90, 96, 88), more: dict | None = None, tag: str = "td") -> list[dict]:
    """省下来的是坐标的功劳，还是分层的功劳？寄存器堆先单独交给工具做成一块，再照同样的办法钉在核心顶上，其余的仍然归工具。"""
    import gzip
    import hand as H
    q = json.loads(gzip.decompress((HERE / "data/nets/tool_rf.at.json.gz").read_bytes()))
    wide, tall, taps = q["sites"], q["rows"], {}
    for r, s in q["taps"]:
        taps.setdefault(r, []).append(s)
    out = []
    for rows in rowset:
        r0 = (rows - tall) // 2 * 2
        fixed = {f"u_core.u_regs.rf.{i}": (s * H.SITE, (r0 + r) * H.ROW, o) for i, (r, s, o) in q["at"].items()}
        # 修天线要在这一块里面的线上接二极管。线还锁着，它做到一半就退出（ODB-0373），插进去的二极管没有摆好，后面的检查一定不过。
        # 所以到这一步把锁都打开；单元是钉住的（FIRM），坐标不会动
        h = {**pinned(fixed), "before_ant": "foreach n [$block getNets] { $n setDoNotTouch 0 }; foreach i [$block getInsts] { $i setDoNotTouch 0 }"}      # 锁线、种树以前拔下存储门，办法都和阵列一样：这一块也是两个 a21oi 存一位，名字也照着起
        # 这一块只填到七成多，里面有空隙。当成一整块宏来用，别的单元不许钻进去：钻进去的，摆合法的那一步挪不出来
        keep = (H.MX * H.SITE, (H.MY + r0) * H.ROW, (H.MX + wide) * H.SITE, (H.MY + rows) * H.ROW)
        y0, y1 = (H.MY + r0) * H.ROW, (2 * H.MY + rows) * H.ROW
        free = (rows - tall) * wide * H.SITE * H.ROW
        out.append({**todo("rtl_tool+rft:ll_a2_g4", **FINAL, **LEAN), "sdc": H.rf_sdc(out="s_w"), "hooks": h, "keepout": keep, "timing_driven": True, "own_taps": [(r, s) for r in range(rows) for s in taps[r - r0 if r0 <= r < r0 + tall else r % 2]], "density": round(min(0.95, 28800 / free + 0.12), 3),
                    "die": ((wide + 2 * H.MX) * H.SITE, (rows + 2 * H.MY) * H.ROW), "fixed": fixed, "pins_avoid": ["top:*", f"left:{y0:.0f}-{y1:.0f}", f"right:{y0:.0f}-{y1:.0f}"], "name": f"hier_u68_r{rows}_{tag}"})
        out[-1] |= more or {}
        if "spread" in (more or {}):                           # 这里疏密是直接给的：抱得紧一点，加在它上面，和 plan_more 一样
            out[-1]["density"] = round(min(0.95, out[-1]["density"] + 0.08), 3)
    return out


def plan_lean() -> list[dict]:
    """钉住阵列的那一份，再给工具两样手工那边一直有的：芯片引脚上只在需要的地方放缓冲器（工具默认每只都放，166 个 buf_2，831 µm²），摆合法以后再做一遍 improve_placement。"""
    return [{**c, **LEAN, "name": f"{c['name']}_lean"} for c in blocks("rtl_tool+rf:ll_a2_g4", "recipe_a2", 28000, (98, 94, 92, 96, 90, 88))]


LEAN = {"push": 0.15, "ports": False, "improve": True}


# 流程里还没有动过的开关，一次只动一个（options.txt 里有全部的单子）。左边是名字，右边是和 LEAN 差在哪里
KNOBS = {
    "td": {"timing_driven": True}, "noroute": {"routability": False}, "nospread": {"pins_spread": False}, "rough": {"gpl_args": " -routability_check_overflow 0.5"},
    "pad1": {"pad": 1}, "wl0.1": {"wl_coef": 0.1}, "wl0.5": {"wl_coef": 0.5}, "even": {"spread": 0.03}, "clump": {"spread": 0.2},
    "P0": {"push": 0.0}, "P0.08": {"push": 0.08}, "P0.22": {"push": 0.22},
    "imp2": {"improve": 2}, "imp0": {"improve": 0}, "ports": {"ports": True},
    "anneal": {"pin_args": " -annealing"},
    "s0": {"slew_margin": 0, "cap_margin": 0}, "s50": {"slew_margin": 50, "cap_margin": 50}, "tr1.5": {"max_tran": 1.5}, "tr0.75": {"max_tran": 0.75}, "f10": {"fanout": 10}, "f100": {"fanout": 100},
    "pre": {"rd_args": " -pre_placement"}, "unbuf": {"unbuffer": True}, "len300": {"rd_args": " -max_wire_length 300"},
    "ndr0": {"cts_args": "-clk_nets clk -sink_clustering_enable"}, "clus10": {"cts_args": CTS["root"] + " -sink_clustering_size 10 -sink_clustering_max_diameter 40"}, "clus30": {"cts_args": CTS["root"] + " -sink_clustering_size 30 -sink_clustering_max_diameter 100"},
    "bal": {"cts_args": CTS["root"] + " -balance_levels"}, "nobal": {"cts_args": CTS["flat"]}, "behind": {"cts_args": "-sink_clustering_enable -apply_ndr half"}, "ckbig": {"cts_bufs": "sky130_fd_sc_hd__clkbuf_4 sky130_fd_sc_hd__clkbuf_8"},
    "S0": {"setup_margin": 0.0}, "S0.2": {"setup_margin": 0.2}, "nobuf": {"setup_args": " -skip_buffering"}, "noclone": {"setup_args": " -skip_gate_cloning"}, "tns0": {"setup_args": " -repair_tns 0"}, "hold1": {"hold_first": True}, "late": {"early_hold": False},
    "post0": {"post_grt": 0}, "post1": {"post_grt": 1}, "post3": {"post_grt": 3}, "postd": {"post_design": True},
    "no0": {"dont_use": "sky130_fd_sc_hd__*_0"}, "wide1.4": {"aspect": 0.71}, "tall1.4": {"aspect": 1.4},
}


def plan_knobs() -> list[dict]:
    """每个开关在两份网表上各试一次：照着做的那一份（98 行）、改过的 RTL（占用 0.58）。走线少了两个百分点以上的，每一方都给。"""
    import hand
    r = next(c for c in plan_lean() if c["name"] == "recipe_a2_r98_lean")
    t = {**todo("rtl_tool:ll_a2_g4", util=0.58, **{**FINAL, **LEAN}), "sdc": hand.latch_sdc(), "name": "th_ll_a2_u0.58_lean"}
    out = [t]
    out += [{**r, "timing_driven": True, "name": "knob_r_td2"}, {**r, "timing_driven": True, "gpl_args": " -keep_resize_below_overflow 1", "name": "knob_r_tdkeep"}, {**t, "timing_driven": True, "gpl_args": " -keep_resize_below_overflow 1", "name": "knob_t_tdkeep"}]
    for k, v in KNOBS.items():
        if "aspect" not in v:                                  # 钉住阵列以后，核心多宽由阵列定
            out.append({**r, **({"density": round(r["density"] + v["spread"] - 0.12, 3)} if "spread" in v else v), "name": f"knob_r_{k}"})
        out.append({**t, **v, "name": f"knob_t_{k}"})
    return out


def plan_synth() -> list[dict]:
    """综合的开关，摆出来再比：综合完的面积差一成的不用试，差不多大的才试。"""
    import hand
    k = {**FINAL, **LEAN, "timing_driven": True}
    out = [{**todo(f"rtl_tool:{n}_g4", util=0.6, **k), "sdc": hand.latch_sdc(), "name": f"syn_t_{n}"} for n in ("ll_a2", "ll_a0", "ll_a1", "ll_a2_nf", "ll_a2_mfs3", "ll_a2_legacy", "ll_d1", "ll_a2_nw")]
    return out + [{**blocks(f"rtl_tool+rf:{n}_g4", "syn", 28000, (96,))[0], **k, "name": f"syn_r_{n}"} for n in ("ll_a2", "ll_a0", "ll_a1", "ll_a2_nf", "ll_a2_mfs3", "ll_a2_legacy", "ll_d1", "ll_a2_nw")]


def plan_lean2() -> list[dict]:
    """别的几方也要有同样的两样。"""
    import hand
    k = {**FINAL, **LEAN}
    free = lambda u: {**todo("rtl_tool+rf+sb:ll_a2_g4", util=u, **k), "sdc": hand.rf_sdc(out="s_w"), "hooks": UNPLUG, "name": f"free_u{u:g}_lean"}                                         # noqa: E731
    th = lambda u: {**todo("rtl_tool:ll_a2_g4", util=u, **k), "sdc": hand.latch_sdc(), "name": f"th_ll_a2_u{u:g}_lean"}                                                             # noqa: E731
    og = lambda u: {**todo("ll_a2_icg_g4", util=u, **k), "name": f"or_ll_a2_icg_u{u:g}_lean"}                                                                                       # noqa: E731
    sb = lambda u: {**todo("rtl2+rf+alu+cnt+sb:ll_a1_g4", util=u, **k), "sdc": hand.rf_sdc(out="s_w"), "hooks": UNPLUG, "name": f"sameb_u{u:g}_lean"}                                   # noqa: E731
    bl = {c["name"]: {**c, **k, "name": f"{c['name']}_lean"} for c in blocks("rtl2+rf+alu+cnt:ll_a1_g4", "block", 27000, (94, 92, 90, 88))}
    return [free(0.6), th(0.62), og(0.73), free(0.55), th(0.58), og(0.7), *bl.values(), sb(0.6), free(0.65), th(0.66), og(0.76), sb(0.65)]


def plan_all(more: dict | None = None, tag: str = "td", heights: dict | None = None) -> list[dict]:
    """开关都试过以后，每一方都用同一套：LEAN 加上看着时序摆。从松到紧，找走线不超过 67% 的里面最密的一颗。"""
    import hand
    k = {**FINAL, **LEAN, "timing_driven": True, **(more or {})}
    h = {"og": (0.76, 0.8, 0.84), "th": (0.66, 0.7, 0.75, 0.68), "free": (0.65, 0.7, 0.75), "sb": (0.65, 0.7, 0.75), "recipe": (94, 92, 90, 88, 96, 98, 100), "block": (92, 90, 88, 94), **(heights or {})}
    out = [{**todo("ll_a2_icg_g4", util=u, **k), "name": f"or_ll_a2_icg_u{u:g}_{tag}"} for u in h["og"]]
    out += [{**todo("rtl_tool:ll_a2_g4", util=u, **k), "sdc": hand.latch_sdc(), "name": f"th_ll_a2_u{u:g}_{tag}"} for u in h["th"]]
    out += [{**todo("rtl_tool+rf+sb:ll_a2_g4", util=u, **k), "sdc": hand.rf_sdc(out="s_w"), "hooks": UNPLUG, "name": f"free_u{u:g}_{tag}"} for u in h["free"]]
    out += [{**todo("rtl2+rf+alu+cnt+sb:ll_a1_g4", util=u, **k), "sdc": hand.rf_sdc(out="s_w"), "hooks": UNPLUG, "name": f"sameb_u{u:g}_{tag}"} for u in h["sb"]]
    out += [{**c, **k, "name": f"{c['name']}_{tag}"} for c in blocks("rtl_tool+rf:ll_a2_g4", "recipe_a2", 28000, h["recipe"]) + blocks("rtl2+rf+alu+cnt:ll_a1_g4", "block", 27000, h["block"])]
    n = max(len(v) for v in h.values())                        # 每一方先各做一颗，再做第二颗
    group = lambda c: re.sub(r"_[ur][\d.]+_.*", "", c["name"])                                                     # noqa: E731
    seen: dict[str, list] = {}
    for c in out:
        seen.setdefault(group(c), []).append(c)
    return [v[i] for i in range(n) for v in seen.values() if i < len(v)]


def plan_more(at: dict | None = None, plain: bool = False) -> list[dict]:
    """单独试的时候在乙上看着有用的三样，加在 plan_all 那一套上面，每一方再试一次：扇出放到 100；摆得紧一点、引脚用退火来放。"""
    one = at or {"og": (0.8,), "th": (0.7,), "free": (0.7,), "sb": (0.7,), "recipe": (92,), "block": (90,)}
    a, b = plan_all({"fanout": 100}, "tdf", one), plan_all({"spread": 0.2, "pin_args": " -annealing"}, "tdc", one)
    for c in b:
        if "density" in c:                                     # 钉住阵列的几份，密度是算好的：同样紧 0.08
            c["density"] = round(min(0.95, c["density"] + 0.08), 3)
    return [x for y in zip(*([plan_all(None, "td", one)] if plain else []), a, b) for x in y]


def pinned(fixed) -> dict[str, str]:
    """寄存器堆那一块钉死的时候，要插进流程里的几句 Tcl。
    送进阵列里去的线，也不许工具在上面插缓冲器：接着的单元钉死了，它插不进去就整个退出。推这些线的门它可以换大。"""
    names = "{" + " ".join(fixed) + "}"
    lock = 'set inner {}; foreach n [$block getNets] { set k 0; foreach x [$n getITerms] { if {[$x isInputSignal] && [info exists arr([[$x getInst] getName])]} { set k 1; break } }; if {$k} { lappend inner $n } }; foreach n $inner { $n setDoNotTouch 1 }; puts "M inner [llength $inner]"'
    # 看着时序摆的时候，全局摆放自己就会插缓冲器：线要在它以前锁上
    return {"before_gpl": f"foreach i {names} {{ set arr($i) 1 }}; {lock}", "after_dpl": f"foreach n $inner {{ $n setDoNotTouch 0 }}; unset_dont_touch {names}; " + UNPLUG["after_dpl"],
            "after_cts": UNPLUG["after_cts"] + f"; set_dont_touch {names}; foreach n $inner {{ $n setDoNotTouch 1 }}"}


def blocks(net: str, tag: str, rest: float, heights: tuple) -> list[dict]:
    """rest：阵列以外的单元，综合完一共多少 µm²，用来定摆放的疏密。"""
    import hand as H
    out = []
    for rows in heights:
        q = H.rf_plan(rows, 496)
        y0, y1 = (H.MY + q["r0"]) * H.ROW, (2 * H.MY + rows) * H.ROW
        free = (rows * 496 - 35 * 496) * H.SITE * H.ROW                        # 阵列占 35 行
        out.append({**todo(net, push=0.3, **FINAL), "sdc": H.rf_sdc(), "hooks": pinned(q["fixed"]), "own_taps": q["taps"], "density": round(min(0.95, rest / free + 0.12), 3),
                    "die": ((496 + 2 * H.MX) * H.SITE, (rows + 2 * H.MY) * H.ROW), "fixed": {i: (s * H.SITE, r * H.ROW, H.ORIENT[(r % 2, f)]) for i, (r, s, f) in q["fixed"].items()},
                    "pins_avoid": ["top:*", f"left:{y0:.0f}-{y1:.0f}", f"right:{y0:.0f}-{y1:.0f}"], "name": f"{tag}_r{rows}"})
    return out


def plan_speed() -> list[dict]:
    """新的时钟树，周期从长到短：原来的 RTL 和改过的 RTL 各能跑多快。"""
    import hand
    a = [{**todo(f"{n}_g4", util=u, period=T, push=0.15, **FINAL), "name": f"sp_{n}_T{T:g}"} for T in (14.0, 12.0, 11.0, 10.0) for n, u in (("ll_d4_icg", 0.5), ("my_speed_1000_ks_icg", 0.45))]
    b = [{**todo(f"rtl_tool:{n}_g4", util=0.5, period=T, push=0.15, **FINAL), "sdc": hand.latch_sdc(), "name": f"sp_th_{n}_T{T:g}"} for T in (16.0, 14.0, 12.0) for n in ("ll_a1", "ll_d4")]
    return [x for y in zip(a, b) for x in y] + a[len(b):]


def plan_ladder() -> list[dict]:
    """对手一步一步变强，每一步都从松往紧找它做得下的最小核心。lad1：只把线的电容换准；lad2：再加时钟门控、挑综合策略；
    lad3：摆放时把周期说短两成；lad4：边沿瞄准 1.2 ns；lad5：时钟树只种到门控单元（small3 里那些）。hold 一直留 0.1。"""
    out = [{**todo("ll_d4", util=u, **BEST), "name": f"lad1_ll_d4_u{u:g}"} for u in (0.55, 0.6, 0.65)]
    out += [{**todo(n, util=u, **BEST), "name": f"lad2_{n}_u{u:g}"} for u in (0.5, 0.55, 0.6) for n in ("ll_d1_icg", "ll_a2_icg", "ll_d4_icg")]
    out += [{**todo(n, util=u, push=0.2, **BEST, fanout=24), "name": f"lad3_{n}_u{u:g}"} for u, n in ((0.6, "ll_d1_icg"), (0.62, "ll_d1_icg"), (0.55, "ll_a1_icg"), (0.55, "ll_a2_icg"))]
    return out + [{**todo(n, util=u, push=0.3, **LOOSE), "name": f"lad4_{n}_u{u:g}"} for u in (0.6, 0.63, 0.66) for n in ("ll_a1_icg", "ll_d1_icg")]


def plan_margins() -> list[dict]:
    """扇出的上限、边沿的上限、hold 的余量：都是流程自己加的保险，不是工艺库的要求。"""
    return [todo("ll_a1_icg", util=0.6, push=0.1, **BEST, fanout=f, max_tran=tr, hold_margin=h) for f, tr, h in ((24, 0.75, 0.1), (24, 1.2, 0.1), (24, 1.2, 0.05), (40, 1.2, 0.02))]


def plan_front() -> list[dict]:
    """周期从长到短，看面积和功耗怎样变。"""
    return [todo(n, util=0.5, period=T, push=0.1, **BEST) for T in (16.0, 14.0, 12.0, 10.0) for n in ("ll_a1_icg", "ll_d1_icg", "ll_d4_icg", "my_speed_3000_icg", "my_speed_1000_ks_icg")]


PLANS = {"rc": plan_rc, "rc2": plan_rc2, "nets": plan_nets, "dense": plan_dense, "small": plan_small, "small2": plan_small2, "small3": plan_small3, "small4": plan_small4, "fast": plan_fast, "packed": plan_packed, "hand": plan_hand, "third": plan_third, "third2": plan_third2, "cts": plan_cts, "post": plan_post, "ladder": plan_ladder, "speed": plan_speed, "same": plan_same, "same2": plan_same2, "block": plan_block, "recipe": plan_recipe, "order": plan_order, "padded": plan_padded, "nowide": plan_nowide, "edge": plan_edge, "gentle": plan_gentle, "lean": plan_lean, "lean2": plan_lean2, "knobs0": lambda: plan_knobs()[0::2], "knobs1": lambda: plan_knobs()[1::2], "knobs2": lambda: [c for c in plan_knobs() if re.search("_td2|_tdkeep", c["name"])], "synth": plan_synth, "all": plan_all, "all2": plan_more, "all3": lambda: plan_more({"og": (0.82,), "th": (0.72,), "free": (0.72,), "sb": (0.72,), "recipe": (90,), "block": (88,)}, True), "hier": plan_hier, "hier2": lambda: plan_hier((94, 92, 90), {"fanout": 100}, "tdf") + plan_hier((94, 92, 90), {"spread": 0.2, "pin_args": " -annealing"}, "tdc"), "hier3": lambda: plan_hier((92, 94), {"setup_margin": 1.0}, "tdm") + plan_hier((92, 94, 90), {"spread": 0.2, "pin_args": " -annealing", "setup_margin": 1.0}, "tdcm"), "hier4": lambda: [c for u in (0.25, 0.35) for c in plan_hier((92, 94), {"spread": 0.2, "pin_args": " -annealing", "push": u}, f"tdc_P{u:g}")], "strobe": plan_strobe, "strobe3": lambda: plan_strobe("same"), "free": lambda: plan_strobe("free"), "hint": lambda: plan_strobe("hint"), "margins": plan_margins, "front": plan_front}


def load() -> dict[str, dict]:
    """做成了的。没做成的不算，下次重来。"""
    return {r["name"]: r for r in map(json.loads, OUT.read_text(encoding="utf-8").splitlines()) if "error" not in r} if OUT.exists() else {}


def recorded() -> dict[str, dict]:
    """书里引用的那些次，录下来的。"""
    import gzip
    f = HERE / "data" / "sweep.json.gz"
    return {r["name"]: r for r in json.loads(gzip.decompress(f.read_bytes()))} if f.exists() else {}


def one(case: dict, threads: int = 2) -> dict:
    case = {**case, "net": str(nets.path(case["netname"]))}
    r = F.place({"allow_congestion": True, "grt_iters": 20, **case}, threads)          # 挤不下也先走完，把超了多少记下来：细布线有时救得回来
    r["case"] = {k: v for k, v in case.items() if k not in ("name", "net")}
    d = F.folder(case)
    for f in d.glob("*"):                                          # 几百次运行，数据库留着太占地方；要接着布线的重做一遍，三十秒
        if f.suffix in (".odb", ".def"):
            f.unlink()
    OUT.parent.mkdir(exist_ok=True)
    with _lock, open(OUT, "a", encoding="utf-8") as f:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return r


def settle(case: dict, threads: int) -> dict:
    """摆好。全局布线的计数器偶尔会减过头，绕成 65534，报“用得太多”就退出，和电路、和挤不挤都没有关系；同一份设置换一种机器又没有事。
    碰上了，把摆放的密度动百分之一再来，结果差不多；最多动三次。"""
    r, was = F.place(case, threads), case.get("density")
    for d in (0.01, -0.01, 0.02):
        if "usage=655" not in r.get("error", ""):
            break
        print(f"全局布线的计数器绕回去了，密度动 {d:+.2f} 再来一次", flush=True)
        case |= {"density": round(was + d, 3)} if was else {"spread": round(0.1 + d, 3)}
        r = F.place(case, threads)
    return r


def run(cases: list[dict], par: int = 2) -> None:
    done = load()
    cases = [c for c in cases if c["name"] not in done]
    for c in cases:
        nets.path(c["netname"])                                    # 先把网表都备好，免得两个进程同时综合同一份
    print(F.HEAD, flush=True)
    with cf.ThreadPoolExecutor(par) as ex:
        for x in cf.as_completed([ex.submit(one, c) for c in cases]):
            print(F.line(x.result()), flush=True)


def main(a: list[str]) -> int:
    if a[:1] == ["run"]:
        os.nice(10)
        par = next((int(x[2:]) for x in a if x.startswith("-p")), 2)          # -p1：一次只跑一个
        for p in a[1:]:
            if not p.startswith("-"):
                run(PLANS[p](), par)
        return 0
    if a[:1] == ["table"]:
        rows = [r for r in {**recorded(), **load()}.values() if len(a) < 2 or re.search(a[1], r["name"])]
        print(F.HEAD)
        for r in sorted(rows, key=lambda r: (r.get("core", 1e9), r.get("count", {}).get("area", 1e9))):
            print(F.line(r))
        return 0
    if a[:1] in (["route"], ["antenna"]):
        threads = next((int(x[2:]) for x in a if x.startswith("-t")), 2)
        every = {c["name"]: c for f in PLANS.values() for c in f()}
        print(F.HEAD, flush=True)
        for n in a[1:]:
            if n.startswith("-"):
                continue
            case = {"allow_congestion": True, "grt_iters": 20, **every[n], "net": str(nets.path(every[n]["netname"]))}
            if a[0] == "antenna":
                case["again"] = True
                r = json.loads((F.folder(case) / "place.json").read_text(encoding="utf-8"))
            else:
                r = settle(case, threads)
            est = {"setup": F.low(r, "setup"), "hold": F.low(r, "hold"), "slews": r.get("slews"), "wire_est": r.get("wire_est")}
            r = F.route(case, threads) if "error" not in r else r
            if "error" not in r:
                r = F.signoff(case)
                r["estimate"], r["case"] = est, every[n]
                with open(OUT.with_name("routed.jsonl"), "a", encoding="utf-8") as f:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
            print(F.line(r), est, {k: v["slew"] for k, v in r.get("corners", {}).items() if k.startswith("max")}, r.get("why", ""), flush=True)
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

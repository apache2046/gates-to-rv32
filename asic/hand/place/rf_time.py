#!/usr/bin/env python3
"""给布完线的寄存器堆算时序，谁做的都用同一把尺子：

    python3 rf_time.py 版图名 …          asic/hand/build/pnr/ 里的目录名；一行一个工艺角

读延迟      读地址变了，多久以后读口稳定
写穿        这个周期正在写的值，多久以后出现在读口：从写数据变化算起（触发器版），或者从 clk 落下、锁存器打开算起（锁存器版）
最短周期    放进流水线里用：所有输入在时钟沿以后 0.35 ns 到（前面是一个触发器），读口要比下一个沿早 0.11 ns 到（后面是一个触发器）。
            时钟高低各占一半，所以锁存器版里从 clk 落下开始的路只有半个周期
保持        时钟升起以后，写脉冲要先关掉，新的东西才许到，负数就是守不住。两种都比，取最险的：
              数据    每一位的写数据，不许在写脉冲关严以前到（bitcell.py 量过：这样存一位，保持时间不大于 0）
              地址    新的写地址、写使能，不许在时钟把这一级门关掉以前到，否则别的字会被开一条缝
            新数据来自 dfxtp_1，按它最快的时候算；两边的时钟同时到。时钟晚到寄存器堆多少，就从里面扣多少
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
import pnr  # noqa: E402
import twin  # noqa: E402
from cellnet import LIB, tool_env  # noqa: E402

TCQ, TSU = {"tt": 0.35, "ss": 0.65, "ff": 0.24}, {"tt": 0.11, "ss": 0.27, "ff": 0.08}         # dfxtp_1：时钟到输出（带两三个小负载）、建立时间
FAST = {"tt": 0.30, "ss": 0.58, "ff": 0.20}                                                   # dfxtp_1 最快多久出数：输出空载，时钟沿很陡

# 存一位的两个门咬成一个环。读口接在 n 上，写 0 的时候信号要走 g → q → n → 读口，这条最慢的路必须有人算。
# OpenSTA 默认自己挑一处把环剪开，剪的恰好是 q → n：写 0 的路没有人算，报告好看，仿真却来不及。只用 set_disable_timing 剪 q 门的反馈脚也没有用，它照样剪它的。
# 两样都写（叫它不要预先剪，再把 n → q 关掉），路是找到了，可是剪过的那一段仍然算成 0。这两行给布局布线的时候用，让它至少看得见这条路；
# 这个文件里量时序，用 twin.py 的替身，一段也不少。
LOOPS = "set sta_dynamic_loop_breaking 1\nforeach i [get_cells -quiet {q_w* *u_q}] { set_disable_timing -from B1 -to Y $i }"

TCL = '''read_liberty {lib}
read_liberty {twin}
read_verilog out_q.v
link_design {top}
{spef}
proc env {{p q su}} {{
    create_clock -name c -period $p [get_ports clk]
    set_propagated_clock [get_clocks c]
    set_input_transition 0.1 [all_inputs]
    set_load 0.005 [all_outputs]
    set_input_delay $q -clock c [all_inputs -no_clocks]
    set_output_delay $su -clock c [all_outputs]
}}
proc slack {{args}} {{
    # 每个路径组只返回一条，时钟门控的检查自成一组：要在几组里取最小的
    set worst 999
    foreach p [find_timing_paths {{*}}$args] {{ set worst [expr min($worst, [get_property $p slack])] }}
    return $worst
}}
env 40 0 0
puts "READ [expr 40 - [slack -from [get_ports raddr*] -to [all_outputs]]]"
puts "DATA [expr 40 - [slack -from [get_ports wdata*] -to [all_outputs]]]"
puts "ADDR [expr 40 - [slack -from [get_ports {{we waddr*}}] -to [all_outputs]]]"
puts "FALL [expr 20 - [slack -fall_from [get_ports clk] -to [all_outputs]]]"
puts "RISE [expr 40 - [slack -rise_from [get_ports clk] -to [all_outputs]]]"
set lo 0.2
set hi 12.0
env $hi {tcq} {tsu}
if {{[slack -path_delay max] < 0}} {{ set lo 12.0; set hi 48.0 }}
while {{$hi - $lo > 0.004}} {{
    set mid [expr ($lo + $hi) / 2]
    env $mid {tcq} {tsu}
    if {{[slack -path_delay max] >= 0}} {{ set hi $mid }} else {{ set lo $mid }}
}}
puts "PERIOD $hi"
env $hi {tcq} {tsu}
report_checks -path_delay max -fields {{cap slew net}} -digits 3
env [expr $hi * 1.2] {fast} {tsu}
puts "EDGE [slack -path_delay min]"
report_checks -path_delay min -fields {{cap slew net}} -digits 3
proc show {{what cells pins}} {{
    foreach i $cells {{ foreach p $pins {{
        puts "PIN $what [get_full_name $i] $p [get_property $i ref_name]"
        report_arrival -digits 4 [get_full_name $i]/$p
    }} }}
}}
# 写脉冲什么时候关：只算时钟这一条路。地址变了也会关掉它，可是那只会更早，所以把地址挪到很早以前去，不让它混进来
env 40 0 0
set_input_delay -10 -clock c [get_ports {{we waddr*}}]
show BIT [get_cells -quiet {{n_w* q_w* *u_n *u_q}}] {{A1 A2}}
show SHUT [get_cells -quiet {{grp_k* g_w? g_w?? *u_g}}] {{A B}}
env 40 0 0
show OPEN [get_cells -quiet {{grp_k* g_w? g_w?? *u_g}}] {{A B}}
puts "=== gating"
report_check_types -clock_gating_setup -clock_gating_hold -digits 3
puts "=== slews"
report_check_types -max_slew -max_capacitance -violators
exit
'''


def hold(log: str, corner: str) -> dict:
    """每一对“关掉”和“新的到了”比一遍。report_arrival 一行一个时钟沿：(c ^) r 最早:最晚 f 最早:最晚。"""
    at: dict[tuple, dict] = {}
    for what, inst, pin, ref, body in re.findall(r"^PIN (\S+) (\S+) (\S+) (\S+)\n((?:\(c .*\n)*)", log, re.M):
        for clk, *v in re.findall(r"^\(c ([\^v])\) r (\S+):(\S+) f (\S+):(\S+)", body, re.M):
            at.setdefault((what, inst, ref), {}).setdefault(pin, {})[clk] = [None if "INF" in x or "-" == x.strip("-")[:1] or x == "---" else float(x) for x in v]
    got = {"数据": [], "地址": []}
    for (what, inst, ref), pins in at.items():
        strobe = [p for p, e in pins.items() if "v" in e and "^" in e]                    # 时钟落下以后会动的那只脚，就是写脉冲、时钟
        if what == "OPEN" or len(strobe) != 1:
            continue
        s, = strobe
        nor = "nor" in ref                                                                # 或非门：时钟升起把它关掉，另一只脚落下把它打开；与门反过来
        off = pins[s]["^"][1 if nor else 3]
        if what == "BIT":
            new = min(x for p, e in pins.items() if p != s and "^" in e for x in (e["^"][0], e["^"][2]) if x is not None)
        else:
            e = at[("OPEN", inst, ref)]
            new = min((e[p]["^"][2 if nor else 0] for p in e if p != s and "^" in e[p]), default=None)
        if off is not None and new is not None:
            got["数据" if what == "BIT" else "地址"].append((new - off + FAST[corner], inst))
    low = {k: min(v) for k, v in (("race_data", got["数据"]), ("race_addr", got["地址"])) if v}
    if not low:
        return {}
    race, worst = min(low.values())
    return {"race": race, "worst": worst, **{k: v for k, (v, _) in low.items()}}


def bare(m: dict, name: str) -> str:
    """还没有布局的网表也能量：建一个只有网表、没有连线的目录。"""
    d = pnr.OUT / f"handplace_bare_{name}"
    d.mkdir(parents=True, exist_ok=True)
    C.write(m, d / "out.v")
    (d / "run.tcl").write_text(f"link_design {m['top']}\n", encoding="utf-8")
    return d.name


def measure(name: str, corner: str = "tt") -> dict:
    d = pnr.OUT / name if not Path(name).is_absolute() else Path(name)
    top = re.search(r"^link_design (\S+)", (d / "run.tcl").read_text(encoding="utf-8"), re.M)[1]
    f = d / f"time_{corner}.tcl"
    f.write_text(TCL.format(twin=twin.lib(corner), spef="read_spef net.spef" if (d / "net.spef").exists() else "", lib=LIB[corner], top=top, tcq=TCQ[corner], fast=FAST[corner], tsu=TSU[corner]), encoding="utf-8")
    (d / "out_q.v").write_text(twin.net((d / "out.v").read_text(encoding="utf-8"), twin.Q), encoding="utf-8")
    exe = J.STA if J.STA.exists() else J.VENV_STA
    r = subprocess.run([str(exe), "-no_splash", "-exit", f.name], cwd=d, env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    log = r.stdout + r.stderr
    f.with_suffix(".log").write_text(log, encoding="utf-8")
    num = {k.lower(): float(v) for k, v in re.findall(r"^(READ|DATA|ADDR|FALL|RISE|PERIOD|EDGE) ([-\d.e]+)", log, re.M)}
    if "period" not in num:
        raise RuntimeError(f"{f.with_suffix('.log')}：" + log[-500:])
    num |= hold(log, corner)
    return {"name": d.name, "corner": corner, **num}


if __name__ == "__main__":
    print(f"{'':<16}工艺角  读延迟 ns  写数据→读口  clk 落下→读口  clk 升起→读口  最短周期 ns  保持 ns")
    for n in sys.argv[1:]:
        for c in ("tt", "ss", "ff"):
            r = measure(n, c)
            t = lambda k: f"{r[k]:.2f}" if abs(r[k]) < 30 else "—"
            print(f"{n.removeprefix('handplace_'):<18}{c:>4}{t('read'):>10}{t('data'):>12}{t('fall'):>13}{t('rise'):>14}{t('period'):>13}" + (f"{r['race']:>10.3f}" if "race" in r else ""))

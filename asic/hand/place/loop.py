#!/usr/bin/env python3
"""时序工具怎样漏掉一条路：两个互相咬住的门，加一个输出缓冲，四种办法各算一遍。

    python3 loop.py

写 0（dn = 1，d = 0）的时候，g 升起 → q 落下 → n 升起 → y 升起，要过三级，这是最慢的一条。
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import judge as J  # noqa: E402
import twin  # noqa: E402
from cellnet import LIB, tool_env  # noqa: E402

NET = '''module pair (input g, d, dn, output y);
    wire n, q;
    sky130_fd_sc_hd__a21oi_1 u_n (.A1(d),  .A2(g), .B1(q), .Y(n));
    sky130_fd_sc_hd__a21oi_1 u_q (.A1(dn), .A2(g), .B1(n), .Y(q));
    sky130_fd_sc_hd__buf_1   u_y (.A(n), .X(y));
endmodule
'''
TCL = '''read_liberty {lib}
read_liberty {twin}
read_verilog pair.v
link_design pair
{more}
create_clock -name c -period 10
set_input_delay 0 -clock c [all_inputs]
set_output_delay 0 -clock c [all_outputs]
report_checks -rise_from g -to y -digits 3
write_sdf -no_timestamp -no_version pair.sdf
exit
'''
OFF, DYN = "set_disable_timing -from B1 -to Y [get_cells u_q]", "set sta_dynamic_loop_breaking 1"
CASES = [("什么都不设", "", False), ("关掉 n → q 那一段", OFF, False), ("不许预先剪环，再关掉 n → q", DYN + "\n" + OFF, False), ("q 换成没有反馈延迟的替身", "", True)]


def main() -> int:
    d = HERE / "build" / "loop"
    d.mkdir(parents=True, exist_ok=True)
    got = []
    for zh, more, cut in CASES:
        (d / "pair.v").write_text(twin.net(NET, twin.Q) if cut else NET, encoding="utf-8")
        (d / "pair.tcl").write_text(TCL.format(more=more, lib=LIB["tt"], twin=twin.lib("tt")), encoding="utf-8")
        exe = J.STA if J.STA.exists() else J.VENV_STA
        log = subprocess.run([str(exe), "-no_splash", "-exit", "pair.tcl"], cwd=d, env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True).stdout
        steps = re.findall(r"([\d.]+) +[\d.]+ ([v^]) (u_\w)/Y|([\d.]+) +[\d.]+ ([v^]) (u_y)/X", log)
        path = "，".join(f"{s[2] or s[5]} {'升' if (s[1] or s[4]) == '^' else '落'} {1000 * float(s[0] or s[3]):.0f} ps" for s in steps)
        late = float(re.search(r"([\d.]+) +data arrival time", log)[1])
        sdf = float(re.search(r"INSTANCE u_n\).*?IOPATH B1 Y \(([\d.]+)", (d / "pair.sdf").read_text(encoding="utf-8"), re.S)[1])
        got.append((late, sdf))
        print(f"{1000 * late:3.0f} ps，SDF 里 q → n {1000 * sdf:3.0f} ps   {zh}（{path}）")
    ok = got[3][0] > max(g[0] for g in got[:3]) and all(g[1] == 0 for g in got[:3]) and got[3][1] > 0
    print("PASS  前三种都比真的快，SDF 里那一段是 0；换成替身才算全" if ok else "FAIL  结果和书上写的不一样：这一版 OpenSTA 可能改过了")
    return not ok


if __name__ == "__main__":
    sys.exit(main())

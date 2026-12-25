"""检查练习 holdfix：时钟树没有动过，三个工艺角的建立时间和保持时间都满足。"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import sta  # noqa: E402

src = Path(sys.argv[1]).resolve()
text = re.sub(r"//.*", "", src.read_text(encoding="utf-8"))
chain = ["clk", "ck_a", "t1", "t2", "t3", "t4", "ck_b"]
for i in range(6):
    if not re.search(rf"clkbuf_4\s+c{i}\s*\(\s*\.A\(\s*{chain[i]}\s*\)\s*,\s*\.X\(\s*{chain[i + 1]}\s*\)\s*\)", text):
        print(f"  时钟树里的 c{i} 被改动了，它应当从 {chain[i]} 接到 {chain[i + 1]}\nFAIL  holdfix")
        sys.exit(1)
if not re.search(r"ff_a\s*\(\s*\.CLK\(\s*ck_a\s*\)", text) or not re.search(r"ff_b\s*\(\s*\.CLK\(\s*ck_b\s*\)", text):
    print("  两只触发器的时钟应当还是 ck_a 和 ck_b\nFAIL  holdfix")
    sys.exit(1)
other = sorted(set(re.findall(r"sky130_fd_sc_hd__(\w+)", text)) - {"dfxtp_1"})
wrong = [c for c in other if not re.match(r"(clk)?buf_|dlygate4s|dlymetal6s|clkdlybuf4s", c)]
if wrong:
    print(f"  数据线上只能放缓冲器和延迟单元，{'、'.join(wrong)} 会把数据变掉\nFAIL  holdfix")
    sys.exit(1)
bad = 0
for corner, name in (("ff", "快角"), ("tt", "典型"), ("ss", "慢角")):
    out = sta.run(f"ex_holdfix_{corner}", [f"read_liberty {sta.pdks.corner_file(sta.P, corner)}", f"read_verilog {src}", "link_design holdfix", "create_clock -name clk -period 1.0 [get_ports clk]",
                                           "set_propagated_clock [get_clocks clk]",
                                           "foreach k {min max} { set p [lindex [find_timing_paths -path_delay $k -from [get_cells ff_a] -to [get_cells ff_b]] 0]\n"
                                           "puts \"@@ $k [expr {$p eq \"\" ? \"none\" : [get_property $p slack]}]\" }"])
    s = dict(re.findall(r"^@@ (\w+) (\S+)", out, re.M))
    if "none" in s.values():
        print("  ff_a 到 ff_b 的路断了\nFAIL  holdfix")
        sys.exit(1)
    hold, setup = float(s["min"]), float(s["max"])
    bad += (hold < 0) + (setup < 0)
    print(f"  {name} {corner}：保持时间 {hold:+.3f} {'✓' if hold >= 0 else '✗'}    建立时间 {setup:+.3f} {'✓' if setup >= 0 else '✗'}")
print(f"FAIL  holdfix：还有 {bad} 处违例" if bad else "PASS  holdfix：三个工艺角都满足")
sys.exit(1 if bad else 0)

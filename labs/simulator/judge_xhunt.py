"""练习 xhunt 的裁判：RTL 仿真、门级仿真、Verilator 的随机初值，三样都要通过。

    python3 -B judge_xhunt.py ex/xhunt.sv
"""
import sys

from gate import synth
from lab import icarus, run, verilator

SRC, TB = sys.argv[1], "ex/tb_xhunt.sv"


def say(name, sims):
    """依次运行几条命令，全部打印 PASS 才算过；不过就把测试台的第一条 FAIL 显示出来。"""
    for note, cmd in sims:
        code, out = run(cmd, timeout=60)
        if code or "PASS" not in out:
            fail = next((t for t in out.split("\n") if "FAIL" in t), "（没有打印 PASS）")
            print(f"  ✗ {name}{note}：{fail.replace('FAIL  xhunt：', '')}")
            return 1
    print(f"  ✓ {name}")
    return 0


synth(SRC, "xhunt", "build/xhunt_gate.v")
sim = verilator("tb_xhunt", [SRC, TB], "build/v_xhunt", "--x-initial", "unique")
bad = say("RTL 仿真（Icarus）", [("", icarus("tb_xhunt", [SRC, TB], "build/xhunt.vvp"))])
bad += say("门级仿真（Icarus）", [("", icarus("tb_xhunt", ["build/xhunt_gate.v", TB], "build/xhunt_gate.vvp"))])
bad += say("寄存器初值随机（Verilator，8 个种子）", [(f"，种子 {s}", [*sim, "+verilator+rand+reset+2", f"+verilator+seed+{s}"]) for s in range(1, 9)])
if bad:
    print(f"FAIL  xhunt：三种仿真里有 {bad} 种不通过")
    sys.exit(1)
print("PASS  xhunt：三种仿真都通过")

"""四个只改了一处的 FIFO，交给几种办法各查一遍，排成一张表。

    python3 -B methods.py

每一格都是一次真实的运行。随机测试写的是第几个周期发现的，形式验证写的是反例有几步。
"""
import re
import subprocess
import sys

BUGS = [("A", "lap", "只在读指针没绕圈时才判得出满"), ("B", "full32", "判断满写成了 32 位的比较"),
        ("C", "push", "满了还照样写"), ("D", "elseif", "同一个周期又写又读，读指针不前进")]
SIMS = [("directed", "tb_directed", []), ("random", "tb_random", []), ("random +mix", "tb_random", ["+mix"]), ("random +mix +flags", "tb_random", ["+mix", "+flags"])]
MISS = "漏掉"


def sh(cmd):
    p = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def lint(dut):
    rc, out = sh(["verilator", "--lint-only", "-Wall", "-Wno-DECLFILENAME", "--top-module", "fifo", dut])
    return re.search(r"%Warning-(\w+)", out)[1] if rc else MISS


def sim(dut, top, plus):
    rc, out = sh(["iverilog", "-g2012", "-s", top, "-o", "build/methods.vvp", dut, "fifo_cov.sv", f"{top}.sv"])
    if rc:
        sys.exit(out)
    rc, out = sh(["vvp", "-n", "build/methods.vvp", *plus])
    m = re.search(r"FAIL  \w+：(\d+) ns", out)
    return f"第 {(int(m[1]) - 21) // 10 + 1} 个周期" if rc and m else MISS       # 20 ns 撤掉复位，之后每 10 ns 一个周期


def formal(task):
    _, out = sh(["sby", "-f", "--prefix", "build/fv", "fifo.sby", task])
    m = re.search(r"failed assertion \S+?(\w+) at .* step (\d+)", out)
    return f"{m[2]} 步，{m[1]}" if m else MISS


print("错误  lint | " + " | ".join(n for n, _, _ in SIMS) + " | 形式验证")
for letter, stem, what in BUGS:
    dut = f"bugs/fifo_{stem}.sv"
    print(f"{letter}：{what} | {lint(dut)} | " + " | ".join(sim(dut, top, plus) for _, top, plus in SIMS) + f" | {formal(stem)}")
good = [lint("fifo.sv"), *(sim("fifo.sv", top, plus) for _, top, plus in SIMS)]
if any(x != MISS for x in good) or "DONE (PASS" not in sh(["sby", "-f", "--prefix", "build/fv", "fifo.sby", "good"])[1]:
    sys.exit("FAIL  methods：正确的 fifo.sv 被误报了")
print("PASS  methods：正确的 fifo.sv，每一种办法都放行")

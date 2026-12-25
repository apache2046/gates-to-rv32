"""Verilator 算对了吗：几十种断言写法，在随机波形上逐周期和参考模型（svamodel.py）对照。

    python3 -B audit.py             打印对照结果
    python3 -B audit.py 7           换一个随机种子
写到 build/audit/：测试台、波形、编译日志。
"""
import random
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

from svamodel import Prop

HERE = Path(__file__).resolve().parent
WORK = HERE / "build" / "audit"
N = 4000
PROPS = [
    "!a || b", "a |-> b", "a |=> b", "a |-> ##2 b", "a |-> ##[1:3] b", "a |-> ##[0:2] b", "a |-> ##[1:$] b", "a |-> ##1 b ##1 c", "a |-> ##1 b ##[1:2] c", "a |=> b ##1 !b",
    "a ##1 b |-> c", "a ##2 b |-> c", "a ##1 b |=> c", "a[*2] |=> b", "a[*3] |-> b", "$rose(a) |-> a[*3]", "a |-> b[*2]", "a |=> b[*2] ##1 c",
    "$fell(a) |-> b", "$rose(a) |-> $past(b)", "$rose(a) |-> $past(b, 2)", "a && !b |=> $stable(c)", "$changed(c) |-> a",
    "a |-> b until c", "a |-> b until_with c", "a |-> b throughout ##2 c", "$rose(a) |-> a throughout ##[1:4] b", "not (a ##1 b)", "a |-> not (b ##1 c)",
    "a ##[1:3] b |-> c", "a ##[1:2] b |=> c", "first_match(a ##[1:3] b) |-> c", "a |-> b[*1:3] ##1 c", "$rose(a) |-> a[*2:3] ##1 !a",
    "a ##1 b[->1] |-> c", "a |=> b[->1] ##1 c", "$rose(a) |-> a throughout b[->1]", "not (a ##1 b ##1 c)", "a |-> (##1 b) or (##3 c)", "a |-> (##1 b) and (##3 c)",
]


def sh(cmd: list[str]) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=WORK, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def testbench() -> str:
    body = "\n".join(f'    p{i}: assert property (@(posedge clk) {p}) else $display("F {i} %0t", $time);' for i, p in enumerate(PROPS))
    return f"""module tb;
    logic clk = 1'b0, a, b, c;
    int   cyc = 0;
    logic [2:0] mem [{N}];
    initial $readmemb("trace.mem", mem);
    always #5 clk = ~clk;
    always @(posedge clk) cyc <= cyc + 1;
    assign {{a, b, c}} = mem[cyc];
{body}
    initial #{N * 10 - 2} $finish;
endmodule
"""


def waves(seed: int) -> dict[str, str]:
    """三根信号，每 100 个周期换一次疏密；第一个周期都是 0。"""
    rnd = random.Random(seed)
    rows = [(0, 0, 0)]
    while len(rows) < N:
        dens = [rnd.choice((0.1, 0.3, 0.5, 0.8)) for _ in range(3)]
        rows += [tuple(int(rnd.random() < d) for d in dens) for _ in range(100)]
    rows = rows[:N]
    (WORK / "trace.mem").write_text("\n".join("".join(map(str, r)) for r in rows) + "\n")
    return {s: "".join(str(r[k]) for r in rows) for k, s in enumerate("abc")}


def main() -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    trace = waves(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
    (WORK / "tb.sv").write_text(testbench())
    rc, log = sh(["verilator", "-f", str(HERE / "verilator.f"), "--top-module", "tb", "-Mdir", "vl", "tb.sv"])
    if rc:
        print(log[-2000:])
        return 1
    _, out = sh(["vl/sim"])
    seen: dict[int, Counter] = defaultdict(Counter)
    for m in re.finditer(r"^F (\d+) (\d+)$", out, re.M):
        seen[int(m.group(1))][(int(m.group(2)) - 5) // 10] += 1
    right, wrong = [], []
    for i, p in enumerate(PROPS):
        want = {t for verdict, t in Prop(p).run(trace) if verdict == "fail"}
        got = set(seen[i])
        (right if want == got else wrong).append((p, len(want), len(want - got), len(got - want)))
    n_warn = len(re.findall(r"%Warning", log))
    print(f"{len(PROPS)} 种写法 × {N} 个周期的随机波形。编译时的警告：{n_warn} 条")
    print(f"\n每个周期都和参考模型一致的 {len(right)} 种（括号里是应当失败的周期数）：")
    half = (len(right) + 1) // 2
    for k in range(half):
        print("  " + "".join(f"{f'{p}  ({n})':<44}" for p, n, _, _ in right[k::half]).rstrip())
    print(f"\n不一致的 {len(wrong)} 种：" + " " * 27 + "应当失败    漏报    误报")
    for p, n, miss, extra in wrong:
        print(f"  {p:<38}{n:>8}{miss:>8}{extra:>8}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

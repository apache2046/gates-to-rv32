#!/usr/bin/env python3
"""同一台状态机换三种编码，各放进 iCE40 HX8K，量查找表和最高频率。

    python3 encodings.py            状态数 4、8、16、32、64，每种规模三台不同的状态机，取平均
    python3 encodings.py auto       不指定编码，看 Yosys 自己选哪一种

状态机是随机生成的：8 根输入、8 根输出；每个状态看其中两根输入，决定去下一个状态、跳到某个状态，还是留在原地。
它不是哪个真实的设计，只用来看“状态变多”本身带来什么。输入输出都先过一级触发器，量到的就只是状态机里面的路径。
"""
import random
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

OUT = Path("build/enc")
SIZES = (4, 8, 16, 32, 64)
MACHINES = (1, 2, 3)
KINDS = {"binary": "二进制", "gray": "Gray", "one-hot": "独热"}


def source(n: int, kind: str, seed: int) -> str:
    """seed 决定转移和输出，kind 只决定每个状态的编码。"""
    rng = random.Random(1000 * n + seed)
    width = (n - 1).bit_length()
    code = [i ^ (i >> 1) if kind == "gray" else i for i in range(n)]
    # 二进制和 Gray 由代码写死，不许工具改；独热交给 Yosys 去换，它知道“只看一位就够”
    attr = "one-hot" if kind == "one-hot" else "none"
    arms = []
    for i in range(n):
        a, b, j = rng.randrange(8), rng.randrange(8), rng.randrange(n)
        arms.append(f"            T{i}: if (in[{a}]) next = T{(i + 1) % n}; else if (in[{b}]) next = T{j};")
    outs = []
    for k in range(8):
        on = [i for i in range(n) if rng.random() < 0.3] or [k % n]
        outs.append(f"    assign out[{k}] = " + " || ".join(f"(state == T{i})" for i in on) + ";")
    names = ", ".join(f"T{i} = {width}'d{c}" for i, c in enumerate(code))
    return "\n".join([
        "module m (input logic clk, rst, input logic [7:0] pin_in, output logic [7:0] pin_out);",
        f"    typedef enum logic [{width - 1}:0] {{{names}}} state_t;",
        f'    (* fsm_encoding = "{attr}" *) state_t state;',
        "    state_t next;",
        "    logic [7:0] in, out;",
        "    always_ff @(posedge clk) begin in <= pin_in; pin_out <= out; end",
        "    always_ff @(posedge clk) if (rst) state <= T0; else state <= next;",
        "    always_comb begin", "        next = state;", "        case (state)", *arms, "            default: next = T0;", "        endcase", "    end",
        *outs, "endmodule", ""])


def measure(job: tuple[int, str, int]) -> tuple[float, float]:
    n, kind, seed = job
    name = f"m{n}_{kind}_{seed}"
    (OUT / f"{name}.sv").write_text(source(n, kind, seed), encoding="utf-8")
    subprocess.run(["yosys", "-q", "-p", f"read_verilog -sv {name}.sv; synth_ice40 -top m -json {name}.json; tee -o {name}.stat stat"],
                   cwd=OUT, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["nextpnr-ice40", "--hx8k", "--package", "ct256", "--json", f"{name}.json", "--pcf-allow-unconstrained", "--seed", "1",
                    "--quiet", "--log", f"{name}.log"], cwd=OUT, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    luts = sum(int(x) for x in re.findall(r"^\s+(\d+)\s+SB_LUT4", (OUT / f"{name}.stat").read_text(), re.M))
    mhz = float(re.findall(r"Max frequency for clock[^:]*: ([\d.]+) MHz", (OUT / f"{name}.log").read_text())[-1])
    return luts, mhz


def auto() -> int:
    for n in (4, 16, 31, 32, 64):
        text = re.sub(r"\(\* fsm_encoding[^*]*\*\) ", "", source(n, "binary", 1))
        (OUT / f"auto{n}.sv").write_text(text, encoding="utf-8")
        r = subprocess.run(["yosys", "-p", f"read_verilog -sv auto{n}.sv; synth -top m"], cwd=OUT, check=True, capture_output=True, text=True)
        kind = re.search(r"mapping auto encoding to `([\w-]+)`", r.stdout)[1]
        print(f"{n:>4} 个状态：Yosys 选了{KINDS[kind]}")
    return 0


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:] == ["auto"]:
        return auto()
    jobs = [(n, k, s) for n in SIZES for k in KINDS for s in MACHINES]
    with ThreadPoolExecutor(4) as pool:
        got = dict(zip(jobs, pool.map(measure, jobs)))
    print("状态数  编码    状态位  查找表  最高频率")
    for n in SIZES:
        for k, zh in KINDS.items():
            rows = [got[n, k, s] for s in MACHINES]
            luts, mhz = (sum(r[i] for r in rows) / len(rows) for i in (0, 1))
            print(f"{n:>4}    {zh}{' ' * (8 - sum(2 if ord(c) > 255 else 1 for c in zh))}{n if k == 'one-hot' else (n - 1).bit_length():>4}   {luts:6.0f}   {mhz:6.0f} MHz")
    return 0


if __name__ == "__main__":
    sys.exit(main())

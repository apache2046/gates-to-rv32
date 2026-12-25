#!/usr/bin/env python3
"""量几组数，页面上的表就是这样来的。

    python3 -B tables.py cores      同一个程序（按 RV32I 编译）放在三种处理器上，RAM 近和远，各要多少个周期
    python3 -B tables.py isr        一次定时器中断：库里的汇编入口，和编译器生成的 interrupt 函数，各花多少
    python3 -B tables.py sizes      hello 有多大：自己的 printf、newlib-nano、完整的 newlib
    python3 -B tables.py speed      同一个程序，模拟器、Verilator、Icarus 各跑多快（只算处理器时间）
加 --json 只打印一行 JSON。
"""
from __future__ import annotations

import json
import re
import resource
import subprocess
import sys
from pathlib import Path

SOC = Path(__file__).resolve().parent
ROOT = SOC.parent
sys.path.insert(0, str(ROOT / "tools"))
from env import iss_bin, tool_env  # noqa: E402

NOCACHE = ["-GIC_BYTES=0", "-GDC_BYTES=0", "-GBPRED=0", "-GDC_WBUF=0"]


def run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, cwd=SOC, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, stdin=subprocess.DEVNULL)
    if p.returncode:
        raise SystemExit(f"{' '.join(cmd)}\n{p.stdout[-2000:]}{p.stderr[-2000:]}")
    return p.stdout


def cpu_time(cmd: list[str]) -> tuple[float, str]:
    """这条命令占用处理器多少秒。电脑忙不忙，它都差不多"""
    a = resource.getrusage(resource.RUSAGE_CHILDREN)
    out = run(cmd)
    b = resource.getrusage(resource.RUSAGE_CHILDREN)
    return b.ru_utime - a.ru_utime + b.ru_stime - a.ru_stime, out


def sim(*args: str) -> str:
    return run([sys.executable, "-B", "sim/build.py", *args]).splitlines()[-1]


def elf(name: str, **knobs: str) -> str:
    out = f"build/{name}.elf"
    run(["make", "-s", f"elf-{name}", *(f"{k}={v}" for k, v in knobs.items())])
    return out


def cores(as_json: bool) -> None:
    program = elf("primes", MARCH="rv32i")
    setups = [("core_multi", ["--cpu", "multi"], []), ("core_sys，没有 cache，不猜分支", [], NOCACHE), ("core_sys，全部打开", [], [])]
    rows = []
    for name, cpu, params in setups:
        cycles = []
        for latency in (1, 10):
            out = run([sim(*cpu, *params, f"-GRAM_LATENCY={latency}"), "--stats", program])
            c, n = re.search(r"(\d+) 个周期，(\d+) 条指令", out).groups()
            cycles.append(int(c))
        a, b = map(int, re.search(r"取指令 (\d+) 次，读写数据 (\d+) 次", out).groups())
        rows.append({"name": name, "insns": int(n), "near": cycles[0], "far": cycles[1], "bus": a + b})
    if as_json:
        return print(json.dumps(rows, ensure_ascii=False))
    print(f"primes，按 RV32I 编译，{rows[0]['insns']} 条指令\n\n处理器                            RAM 等 1 个周期    等 10 个周期    往总线上发的请求")
    for r in rows:
        pad = 32 - sum(2 if ord(ch) > 127 else 1 for ch in r["name"])
        print(f"{r['name']}{' ' * pad}{r['near']:>12}{r['far']:>18}{r['bus']:>16} 次")


def isr(as_json: bool) -> None:
    rows = []
    for name, what in (("blink", "trap.S，再调用 C 函数"), ("blink_attr", "interrupt 属性")):
        elf(name)
        run([sim(), "--trace", f"build/{name}.trace", "--cycles", "--max", "3M", f"build/{name}.elf"])
        spans, start = [], None
        for line in (SOC / f"build/{name}.trace").read_text().splitlines():
            f = line.split()
            if f[-1].startswith("I"):
                start = [int(f[0]), 0]
            if start:
                start[1] += 1
                if f[2] == "30200073":                    # mret
                    spans.append((int(f[0]) - start[0] + 1, start[1]))
                    start = None
        rows.append({"name": name, "what": what, "times": len(spans), "first": spans[0][0], "cycles": spans[-1][0], "insns": spans[-1][1]})
    if as_json:
        return print(json.dumps(rows, ensure_ascii=False))
    print("程序         第几次    指令    周期")
    for r in rows:
        print(f"{r['name']:<12} 第 1 次        {r['first']:>6}\n{'':<12} 第 {r['times']} 次{r['insns']:>6}  {r['cycles']:>6}")


def sizes(as_json: bool) -> None:
    rows = []
    for name, knobs in (("自己写的 printf.c", {}), ("newlib-nano", {"NEWLIB": "1", "LIBS": "--specs=nano.specs"}), ("完整的 newlib", {"NEWLIB": "1"})):
        run(["make", "-s", "elf-hello", *(f"{k}={v}" for k, v in knobs.items())])
        out = tool("size", "build/hello.elf")
        text, data, bss = map(int, out.splitlines()[1].split()[:3])
        rows.append({"name": name, "text": text, "data": data, "bss": bss})
    if as_json:
        return print(json.dumps(rows, ensure_ascii=False))
    print("hello 用的 printf           指令和常数    有初值的变量    没有初值的变量")
    for r in rows:
        pad = 26 - sum(2 if ord(ch) > 127 else 1 for ch in r["name"])
        print(f"{r['name']}{' ' * pad}{r['text']:>10}{r['data']:>14}{r['bss']:>16}")


def tool(name: str, *args: str) -> str:
    found = sorted((ROOT / ".tools").glob(f"xpack-riscv-none-elf-gcc-*/bin/riscv-none-elf-{name}"))
    return run([str(found[-1]) if found else f"riscv64-unknown-elf-{name}", *args])


def speed(as_json: bool) -> None:
    """程序都是 primes（按 RV32I 编译）。慢的跑小一点的 N，按每秒多少条指令、多少个周期来比"""
    big = "build/primes_big.elf"
    run(["cp", elf("primes", MARCH="rv32i", DEFS="-DN=60000"), big])
    run(["make", "-s", "hex-primes", "MARCH=rv32i", "DEFS=-DN=600"])
    run(["make", "-s", "icarus-hello", "CPU=multi"])      # 顺便编译出 Icarus 的那一份
    count = lambda out, unit: int(re.search(rf"(\d+) {unit}", out)[1])  # noqa: E731
    rows = []

    def add(name: str, cmd: list[str], program: str, stats: bool = True, insns: int = 0, times: int = 3) -> None:
        best, out = min((cpu_time(cmd + [program]) for _ in range(times)), key=lambda r: r[0])
        cycles = count(out, "个周期") if stats else 0
        rows.append({"name": name, "seconds": best, "cycles": cycles, "insns": count(out, "条指令") if stats or not insns else insns})

    both = run([sim("--cpu", "multi"), "--stats", big])
    insns = count(both, "条指令")
    add("指令集模拟器 iss", [str(iss_bin()), "--ram", "128K"], big, stats=False, insns=insns)
    add("Verilator，core_sys", [sim(), "--stats"], big)
    add("Verilator，core_sys，逐条对照", [sim(), "--stats", "--lockstep"], big)
    add("Verilator，core_multi", [sim("--cpu", "multi"), "--stats"], big)
    add("Icarus，core_multi", ["vvp", "-n", "build/tb_soc_hello.vvp"], "+hex=build/primes.hex", times=1)
    if as_json:
        return print(json.dumps(rows, ensure_ascii=False))
    print("                                     指令        周期     处理器时间    每秒执行的指令    每秒仿真的周期")
    for r in rows:
        pad = 32 - sum(2 if ord(ch) > 127 else 1 for ch in r["name"])
        rate = lambda n: f"{n / r['seconds'] / 1e6:10.2f} 百万" if n else " " * 15  # noqa: E731
        print(f"{r['name']}{' ' * pad}{r['insns']:>9}{r['cycles'] or '':>12}{r['seconds']:>11.2f} 秒  {rate(r['insns'])}  {rate(r['cycles'])}")


def main() -> int:
    jobs = {"cores": cores, "isr": isr, "sizes": sizes, "speed": speed}
    names = [a for a in sys.argv[1:] if not a.startswith("-")]
    if len(names) != 1 or names[0] not in jobs:
        print(__doc__)
        return 2
    jobs[names[0]]("--json" in sys.argv)
    return 0


if __name__ == "__main__":
    sys.exit(main())

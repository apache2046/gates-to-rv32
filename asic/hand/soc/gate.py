"""门级的核和课程原来的 RTL 并排跑同样的程序，每个周期比一遍引脚（tb/lockstep.sv）。

    python3 gate.py 网表.v              全部：41 个官方测试、cpu/trap 的示例程序、40 个随机程序（带中断）
    python3 gate.py 网表.v quick        官方测试和示例程序
    python3 gate.py 网表.v 程序.hex …   只跑这几个

网表的顶层是 soc_top（整台小计算机）时用 tb/lockstep_soc.sv：两边各带一块 SRAM，连 SRAM 的脚一起比。
"""
from __future__ import annotations

import concurrent.futures as cf
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "asic/hand/lib"), str(ROOT / "tools"), str(ROOT / "asic/power")]
import cellsim  # noqa: E402
import cpu  # noqa: E402
from env import tool_env  # noqa: E402

B = HERE / "build" / "gate"
PROGS = "csr ecall illegal misalign wrongpath twice order sum fib bytes call hello arith mem branch jump indep hz_data hz_load hz_branch".split()


def sh(cmd: list, cwd: Path) -> str:
    r = subprocess.run([str(x) for x in cmd], cwd=cwd, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if r.returncode:
        raise RuntimeError(r.stdout[-1500:])
    return r.stdout


def iverilog(args: list, d: Path) -> None:
    """编译成 d/tb.vvp。先删掉旧的，编完看新的在不在：错误恰好是 256 的倍数时 Icarus 的退出码是 0，旧的 tb.vvp 留着，跑的就是上一次的电路。"""
    (d / "tb.vvp").unlink(missing_ok=True)
    text = sh(["iverilog", "-o", "tb.vvp", *args], d)
    if not (d / "tb.vvp").exists():
        raise RuntimeError("Icarus 说编好了，却没有结果：" + text[-1000:])


def build(net: Path, tag: str) -> Path:
    d = B / tag
    d.mkdir(parents=True, exist_ok=True)
    text = net.read_text(encoding="utf-8")
    soc = re.search(r"\bmodule soc_top\b", text) is not None
    text = re.sub(r"\bmodule soc_top\b", "module soc_gate", text) if soc else re.sub(r"\bmodule rv32_top\b", "module rv32_gate", text)
    if not soc and "module rv32_gate" not in text:
        raise RuntimeError("网表里没有 rv32_top")
    text = re.sub(r"(?ms)^\s*sky130_\w+__(?:tap|decap|fill|diode)\w*\s[^;]*;", "", text)         # 没有逻辑的单元：井抽头、去耦电容、填充、天线二极管
    (d / "gate.v").write_text(text, encoding="utf-8")
    cellsim.write(d / "gate.v", d / "cells.v")
    rtl = [*cpu.files(HERE / "没有这个目录"), ROOT / "asic/gds/designs/rv32/rv32_top.sv"]
    tb = "lockstep"
    if soc:
        import pnr
        tb = "lockstep_soc"
        where = pnr.pdk() / "libs.ref/sky130_sram_macros"
        where = where if where.is_dir() else HERE / "build/sram"            # 和 soc.py 的 macro 一样：PDK 里没有宏的机器，用另外拷来的一份
        ram = (where / "verilog/sky130_sram_1kbyte_1rw1r_32x256_8.v").read_text(encoding="utf-8")
        line = re.search(r"(?m)^reg \[DATA_WIDTH-1:0\]\s+mem \[0:RAM_DEPTH-1\];$", ram)[0]
        (d / "sram.v").write_text(ram.replace(line, "").replace("  input  clk0;", f"{line}\n  input  clk0;", 1), encoding="utf-8")         # 库里的模型先用 mem 后声明，Icarus 不收：把声明挪到前面，别的不动
        rtl += [ROOT / "asic/gds/designs/soc/soc_top.sv", "sram.v"]
    iverilog(["-g2012", "-gno-specify", "-s", tb, "cells.v", "gate.v", *rtl, HERE / f"tb/{tb}.sv"], d)
    return d


def programs(quick: bool) -> list[tuple[Path, int]]:
    """（程序，每隔几个周期来一次中断）。示例和随机程序在 build/gate/progs 里现做。"""
    sys.path.insert(0, str(ROOT / "tools"))
    p = B / "progs"
    p.mkdir(parents=True, exist_ok=True)
    out = [(f, 0) for f in sorted((ROOT / "cpu/tests/hex/small/rv32ui").glob("*.hex"))]
    for n in PROGS:
        src = next(d / f"{n}.s" for d in (ROOT / "cpu/trap/prog", ROOT / "cpu/prog", ROOT / "cpu/pipeline/prog", *sorted((ROOT / "cpu").glob("*/prog"))) if (d / f"{n}.s").exists())
        if not (p / f"{n}.hex").exists():
            sh([sys.executable, "-B", ROOT / "tools/rvasm.py", src, "-o", p / f"{n}.hex"], p)
        out.append((p / f"{n}.hex", 0))
    if not quick:
        if len(list((p / "random").glob("*.hex"))) < 40:
            sh([sys.executable, "-B", ROOT / "tools/rvgen.py", "--emit", p / "random", "--count", "40", "--isa", "rv32i_zicsr_zicntr", "--inject", "37"], p)
        out += [(f, 37) for f in sorted((p / "random").glob("*.hex"))]
    return out


def run(d: Path, progs: list[tuple[Path, int]], par: int = 2) -> tuple[int, int, list[str]]:
    def one(x):
        f, irq = x
        t = sh(["vvp", "-n", "tb.vvp", f"+hex={f}", *([f"+irq={irq}"] if irq else [])], d)
        return f.stem, next((y.strip() for y in t.split("\n") if y.strip().startswith(("PASS", "FAIL", "TIMEOUT"))), "FAIL  没有结论：" + t[-200:])
    bad, cycles = [], 0
    with cf.ThreadPoolExecutor(par) as ex:
        for name, y in ex.map(one, progs):
            m = re.search(r"(\d+) 个周期", y)
            cycles += int(m[1]) if m else 0
            if not y.startswith("PASS"):
                bad.append(f"{name}：{y}")
    return len(progs), cycles, bad


def check(net: Path, tag: str, quick: bool = False) -> tuple[bool, str]:
    n, cycles, bad = run(build(Path(net), tag), programs(quick))
    return not bad, f"{n} 个程序，{cycles:,} 个周期，每个周期的引脚都和原来的 RTL 一样" if not bad else f"{len(bad)} / {n} 个程序不一样：" + "；".join(bad[:3])


def main(a: list[str]) -> int:
    if not a:
        print(__doc__)
        return 0
    os.nice(10)
    net = Path(a[0]).resolve()
    tag = f"{net.parent.name}_{net.stem}"
    hexes = [Path(x).resolve() for x in a[1:] if x.endswith(".hex")]
    if hexes:
        n, cycles, bad = run(build(net, tag), [(h, 0) for h in hexes])
        ok, msg = not bad, f"{n} 个程序，{cycles:,} 个周期；" + "；".join(bad)
    else:
        ok, msg = check(net, tag, "quick" in a)
    print(("PASS  " if ok else "FAIL  ") + msg)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

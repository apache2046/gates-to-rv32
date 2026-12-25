#!/usr/bin/env python3
"""代码覆盖率：你的 SystemVerilog 测试台把正确的设计 golden/ptimer.sv 走遍了没有。

    python3 -B cov.py ex/bughunt/tb_hunt.sv [+运行参数 …]

用 Verilator 编译、运行，再读它留下的 coverage.dat，只统计设计本身，不算测试台：
    行      每一段语句执行过没有            分支    每个 if / case 的每一条路走过没有
    条件    && || 两边各种取值出现过没有    翻转    每个信号的每一位，0 变 1 和 1 变 0 都发生过没有
后面列出没走到的地方。它们不一定是错，但每一处都是“这里我还没试过”。
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DUT = HERE / "golden" / "ptimer.sv"
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from env import tool_env  # noqa: E402

KIND = {"line": "行", "branch": "分支", "expr": "条件", "toggle": "翻转"}
# 规格书里有名字的：寄存器和端口。别的信号是这份设计自己的事，只报个数
NAMED = set("en one ie flag presc period cmp count capt rst we addr wdata rdata cap pwm irq".split())


def sh(cmd: list[str], cwd: Path) -> str:
    r = subprocess.run(cmd, cwd=cwd, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=900)
    if r.returncode:
        print(r.stdout[-3000:])
        sys.exit(f"FAIL  {cmd[0]} 返回 {r.returncode}")
    return r.stdout


def points(dat: Path) -> list[tuple[str, int, str, int]]:
    """(种类, 行号, 说明, 次数)，只留设计文件里的。"""
    out = []
    for t in dat.read_text(encoding="utf-8", errors="replace").split("\n"):
        m = re.match(r"C '(.*)' (\d+)$", t)
        if not m:
            continue
        f = dict(p.split("\x02", 1) for p in m.group(1).split("\x01") if "\x02" in p)
        if f.get("f", "").endswith(DUT.name):
            out.append((f["t"], int(f["l"]), f.get("o", ""), int(m.group(2))))
    return out


def words(what: str) -> str:
    """把 Verilator 对一个条件的写法翻译成人话。例：($unsigned(1'(((flag & ie)) >> (32'h1)))==1) => 1"""
    m = re.fullmatch(r"\(\$unsigned\(1'\(\((.+)\) >> \(32'h([0-9a-f]+)\)\)\)==(\d)\) => \d", what)
    return f"{m.group(1)} 的第 {int(m.group(2), 16)} 位是 {m.group(3)}" if m else what


def ranges(bits: list[int]) -> str:
    """[7,6,5,2] → 7:5,2"""
    bits, out = sorted(bits, reverse=True), []
    while bits:
        hi = lo = bits.pop(0)
        while bits and bits[0] == lo - 1:
            lo = bits.pop(0)
        out.append(f"{hi}:{lo}" if hi != lo else str(hi))
    return ",".join(out)


def main() -> int:
    if len(sys.argv) < 2 or not sys.argv[1].endswith(".sv"):
        sys.exit("用法：python3 -B cov.py ex/bughunt/tb_hunt.sv（只支持 SystemVerilog 测试台）")
    tb = Path(sys.argv[1]).resolve()
    d = HERE / "build" / "cov" / tb.stem
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    sh(["verilator", "--binary", "--timing", "--assert", "--coverage", "-Wno-fatal", "-Wno-lint", "-Wno-style", "-Wno-TIMESCALEMOD", "--quiet", "-CFLAGS", "-O0",
        f"-I{tb.parent}", "--top-module", tb.stem, "-Mdir", "v", "-o", "sim", str(DUT), str(tb)], d)
    said = sh(["v/sim", "+verilator+quiet", *sys.argv[2:]], d)
    pts = points(d / "coverage.dat")
    src = DUT.read_text(encoding="utf-8").split("\n")

    print(f"{sys.argv[1]} 在正确的设计上的代码覆盖率")
    for k, name in KIND.items():
        mine = [p for p in pts if p[0] == k]
        hit = sum(p[3] > 0 for p in mine)
        print(f"  {name:<{6 - len(name)}}{hit:4} / {len(mine):<4}{100 * hit / max(len(mine), 1):5.0f}%")
    miss = sorted({(p[1], p[0], p[2]) for p in pts if p[3] == 0 and p[0] in ("branch", "expr")})
    if miss:
        print("没有走到的分支和条件：")
        for line, k, what in miss:
            code = re.sub(r"\s*//.*", "", src[line - 1]).strip()
            print(f"  第 {line} 行  {code}" + (f"    没有出现过：{words(what)}" if k == "expr" else ""))
    still: dict[str, list[int]] = {}
    seen: dict[tuple[str, int], int] = {}
    for k, _, what, n in pts:
        m = re.match(r"([\w.]+)(?:\[(\d+)\])?:", what) if k == "toggle" else None
        if m:
            key = (m.group(1), int(m.group(2) or -1))
            seen[key] = seen.get(key, 0) + n
    for (sig, bit), n in seen.items():
        if n == 0:
            still.setdefault(sig, []).append(bit)
    if still:
        print("从头到尾没有变过的位：")
        row = " "
        for w in [sig + ("" if bits == [-1] else f"[{ranges(bits)}]") for sig, bits in still.items() if sig in NAMED]:
            if len(row) + len(w) > 92:
                print(row)
                row = " "
            row += " " + w
        print(row)
        inner = [sig for sig in still if sig not in NAMED]
        if inner:
            print(f"  另有 {len(inner)} 个内部信号，也有没变过的位")
    last = [t for t in said.split("\n") if re.match(r"\s*(PASS|FAIL)", t)]
    print(last[-1] if last else "（测试台没有打印 PASS）")
    return 0


if __name__ == "__main__":
    sys.exit(main())

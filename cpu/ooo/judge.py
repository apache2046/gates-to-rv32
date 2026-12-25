#!/usr/bin/env python3
"""检查乱序一章的练习（make ex-名字 调用）。用法：python3 -B judge.py 名字 ex|sol

每一项都拿真实的仿真来比，不存标准答案。通过时最后一行以 PASS 开头，退出码 0。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import rvasm  # noqa: E402
from env import tool_env  # noqa: E402

OUT = HERE / "build"
BIG = ("ROB=64", "RS=32", "LSQ=16")


def make(*args: str) -> tuple[int, str]:
    p = subprocess.run(["make", "-s", *args], cwd=HERE, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def fail(why: str) -> int:
    print(f"FAIL  {why}")
    return 1


def need(ok: bool, why: str) -> None:
    if not ok:
        sys.exit(fail(why))


def says(out: str, n: int = 8) -> str:
    keep = [t for t in out.split("\n") if re.match(r"FAIL|超时|      (模拟器|处理器|反例)|%?(Warning|Error)|\S+\.sv:\d+: (error|syntax)", t)]
    return "\n".join((keep or out.strip().split("\n")[-n:])[:n])


def cycles(prog: str, *args: str) -> tuple[int, int]:
    """（周期数，指令数），逐条和模拟器核对过。"""
    rc, out = make(f"cosim-{prog}", *args)
    m = re.search(r"共 (\d+) 个周期，(\d+) 条指令", out)
    need(rc == 0 and m is not None, f"{prog} 没有跑对：\n{says(out)}")
    return int(m.group(1)), int(m.group(2))


def pipe(prog: str, *args: str) -> list[dict]:
    rc, out = make(f"pipe-{prog}", "VIEW=--json", *args)
    line = next((t for t in out.split("\n") if t.startswith("{")), "")
    need(rc == 0 and line != "", f"{prog} 没有跑起来：\n{says(out)}")
    return json.loads(line)["rows"]


# ───────────────────────── ① 手算 ─────────────────────────
def hand(d: str) -> int:
    lines = [[x.strip() for x in t.split("|")] for t in (HERE / d / "hand.txt").read_text(encoding="utf-8").split("\n") if t.strip() and not t.startswith("#")]
    need(len(lines) == 6 and all(len(x) == 5 for x in lines), "六行的格式被改动了：只改问号")
    OUT.mkdir(exist_ok=True)
    src = OUT / "ex_hand.s"
    text = "        la    s0, v\n        li    a2, 6\n        li    a3, 7\n        nop\n        nop\nbegin:\n" + "".join(f"        {x[0]}\n" for x in lines) + "        ebreak\n        .data\nv:      .word 9\n"
    src.write_text(text, encoding="utf-8")
    begin = rvasm.assemble(text).symbols["begin"]
    rows = [r for r in pipe("ex_hand", f"SRC={src}", "WIDTH=1", "PLUS=+lat=4") if r["r"] and r["pc"] >= begin][:6]
    need([r["pc"] for r in rows] == [begin + 4 * k for k in range(6)], "六条指令没有都提交")
    t0, bad = rows[0]["d"] - 1, 0
    for x, r in zip(lines, rows):
        for name, got, want in zip(("开始算", "上总线", "提交"), x[2:], (r["x"] - t0, r["c"] - t0, r["r"] - t0)):
            if got != str(want):
                bad += fail(f"{x[0]}：“{name}”填的是 {got}" + ("" if got in ("?", "？", "") else "，处理器不是在这个周期"))
    if bad:
        return 1
    print("PASS  hand：六条指令、十八个数，和处理器一个不差")
    return 0


# ───────────────────────── ② 听总线，挑最老的 ─────────────────────────
def listen(d: str) -> int:
    f = f"DUT={d}/listen/rs__mine.sv"
    for target in (["cosim-all", "PLUS=+max=5000"], ["dense", "N=60"], ["slow", "N=60"]):
        rc, out = make(*target, f, "VSFLAGS=--max 200000")
        stuck = "，程序停不下来" if "没有停机" in out or "超时" in out else ""
        if stuck and target[0] != "cosim-all":           # 示例程序里几乎没有乘除，所以这两种错误要到这里才停住
            stuck += "。两种可能：四条总线没有全听，漏掉的那条上有乘除的结果；或者挑的不是最老的，乘除的 station 一次只看一条，它等的那一条就在旁边，永远轮不到"
        elif stuck:
            stuck += "，有的指令永远等不到它的操作数"
        need(rc == 0, f"make {target[0]} {f} 没有通过{stuck}：\n{says(out, 3)}")
        print(f"make {target[0]}：结果都对")
    rc, out = make("perf", f)
    if rc:
        print(says(out))
        return fail("结果都对，但是比原来慢：没有让最老的先走")
    print(out.strip().split("\n")[-1] + "\nPASS  listen")
    return 0


# ───────────────────────── ③ 找错误 ─────────────────────────
def hunt(d: str) -> int:
    words = rvasm.assemble((HERE / d / "hunt.s").read_text(encoding="utf-8")).words
    n, _ = cycles("ex_hunt", f"SRC={d}/hunt.s")
    need(words.count(0x00100073) >= 1 and len(words) <= 12, f"程序有 {len(words)} 条指令，最多 12 条，而且要以 ebreak 结束")
    rc, out = make("cosim-ex_hunt", f"SRC={d}/hunt.s", "BUG=core_ooo__hunt", "PLUS=+max=3000")
    if rc == 0:
        return fail("有错的那颗也跑完了：它还藏得好好的")
    print(f"正确的处理器 {n} 个周期跑完；有错的那颗：{says(out, 1)}\nPASS  hunt")
    return 0


# ───────────────────────── ④ 用得上大窗口的循环 ─────────────────────────
def window(d: str) -> int:
    src = f"SRC={d}/window.s"
    words = rvasm.assemble((HERE / d / "window.s").read_text(encoding="utf-8")).words
    need(len(words) <= 16, f"程序有 {len(words)} 条指令，最多 16 条")
    late = "PLUS=+lat=40"
    loads = sum(1 for r in pipe("ex_window", src, late) if r["r"] and r["insn"] & 0x7F == 0x03)
    need(loads >= 40, f"取数至少要做 40 次，现在只有 {loads} 次")
    small, big = cycles("ex_window", src, late)[0], cycles("ex_window", src, late, *BIG)[0]
    print(f"ROB 16 项：{small} 个周期；ROB 64 项：{big} 个周期")
    if 2 * big > small:
        return fail("大的 ROB 没有派上用场：每一次取数的地址，是不是都在等上一次取回来的数？")
    print("PASS  window")
    return 0


# ───────────────────────── ⑤ 乱序反而慢 ─────────────────────────
def lose(d: str) -> int:
    words = rvasm.assemble((HERE / d / "lose.s").read_text(encoding="utf-8")).words
    need(len(words) <= 16, f"程序有 {len(words)} 条指令，最多 16 条")
    ooo, n = cycles("ex_lose", f"SRC={d}/lose.s")
    rc, out = make("dual-ex_lose", f"SRC={HERE / d / 'lose.s'}")
    m = re.search(r"共 (\d+) 个周期", out)
    need(rc == 0 and m is not None, f"双发射的核没有跑对：\n{says(out)}")
    two = int(m.group(1))
    print(f"{n} 条指令，双发射 {two} 个周期，乱序 {ooo} 个周期，多了 {100 * (ooo / two - 1):.0f} %")
    if ooo < 1.1 * two:
        return fail("乱序的核要多花一成以上。它什么时候会白干？")
    print("PASS  lose")
    return 0


# ───────────────────────── ⑥ 提前改道 ─────────────────────────
def early(d: str) -> int:
    f = f"DUT={d}/early/core_ooo__early.sv"
    for target in (["cosim-all"], ["vsim-random", "N=60"], ["irq", "N=60"], ["slow", "N=60"], ["platform"]):
        rc, out = make(*target, f, "VSFLAGS=--max 1000000")
        need(rc == 0, f"make {target[0]} {f} 没有通过：\n{says(out)}")
        print("通过：" + out.strip().split("\n")[-1])
    import measure
    st, got = measure.Store(False), {}
    exes = {}
    for k, extra in (("before", []), ("after", [f])):
        rc, out = make("sim-path", "MAP=platform", *extra)
        need(rc == 0, f"编译不过：\n{says(out)}")
        exes[k] = out.strip().split("\n")[-1]
    names = ["sort", "fib", "interp", "coremark"]
    for k, exe in exes.items():
        out = measure.sh([str(HERE / exe), "--json", *[str(measure.dual.elf(n)) for n in names]])
        got[k] = {r["name"]: r["cycles"] for r in map(json.loads, (t for t in out.split("\n") if t.startswith("{")))}
    del st
    print("周期数：" + "，".join(f"{n} {got['before'][n]} → {got['after'][n]}" for n in names))
    gain = {n: 1 - got["after"][n] / got["before"][n] for n in names}
    if gain["sort"] < 0.05 or gain["fib"] < 0.05:
        return fail("结果都对，但 sort 和 fib 都应当省下 5 % 以上的周期")
    print("PASS  early：" + "，".join(f"{n} 省了 {100 * g:.0f} %" for n, g in gain.items()))
    return 0


ALL = {"hand": hand, "listen": listen, "hunt": hunt, "window": window, "lose": lose, "early": early}
if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ALL:
        sys.exit(__doc__)
    sys.exit(ALL[sys.argv[1]](sys.argv[2]))

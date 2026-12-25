#!/usr/bin/env python3
"""检查练习（make ex-名字 调用）：python3 -B judge.py 名字 目录，目录是 ex 或 sol。

  iron       ex/iron.txt      按铁律算七个数
  stopwatch  ex/stopwatch.c   把 mcycle 拨到快要进位的地方，看 64 位的读法对不对
  layout     ex/layout.c      结果不变，total() 至少快到 2 倍
  hunt       ex/hunt.s        慢核比正常的核至少多用四分之一的周期，miss 次数相同
  faster     ex/faster/       改 core_trap：功能全对，十个程序平均少用 5% 的周期，最长的路不变长
另外两个不是检查：
  shelf      看 layout 的账本            suspect    慢核和正常的核，十二个程序逐个比
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import gauge as g
import perf

HERE = g.HERE


def bad(text: str) -> int:
    print(f"FAIL  {text}")
    return 1


def answers(path: Path) -> dict[str, str]:
    return {m.group(1): m.group(2) for m in re.finditer(r"^(\w)\s*=\s*(\S+)", path.read_text(encoding="utf-8"), re.M)}


# ───────────────────────── iron ─────────────────────────
def iron(d: str) -> int:
    path = HERE / d / "iron.txt"
    text = path.read_text(encoding="utf-8")
    row = lambda k: [float(x.replace(",", "")) for x in re.search(rf"^#\s+{k}\s+([\d,]+)\s+([\d,]+)\s+([\d.]+) MHz", text, re.M).groups()]
    (n1, c1, f1), (n2, c2, f2) = row("甲"), row("乙")
    cycles, wrong = (float(x.replace(",", "")) for x in re.search(r"^#\s+一共 ([\d,]+) 个周期，其中 ([\d,]+) 个", text, re.M).groups())
    want = {"a": c1 / n1, "b": c2 / n2, "c": f1 / (c1 / n1), "d": f2 / (c2 / n2), "e": c1 / f1 / 1000, "f": c2 / f2 / 1000, "g": (c1 / f1) / (c2 / f2), "h": cycles / (cycles - wrong)}
    got, off = answers(path), []
    for k, w in want.items():
        try:
            v = float(got.get(k, "?"))
        except ValueError:
            off.append(f"{k} 还没有填")
            continue
        if abs(v - w) > max(0.006, 0.005 * w):           # 中间一步先四舍五入过，也算对
            off.append(f"{k} 填的是 {got[k]}，不对")
    return bad("；".join(off)) if off else print("PASS  iron：八个数都对") or 0


# ───────────────────────── 在 core_sys 上跑读者写的程序 ─────────────────────────
def compiled(name: str, sources: list[str], tag: str) -> Path:
    """编译读者的文件；编译不过就把编译器说的话打印出来。"""
    try:
        return g.elf(name, "rv32imac", sources=[f"../perf/{s}" for s in sources], tag=tag)
    except SystemExit as e:
        print("\n".join(t for t in str(e).splitlines() if "error" in t or "Error" in t)[:1500])
        sys.exit(bad("编译没有通过") or 1)


def outcome(prog: Path, variant: str = "", lat: int = 10) -> tuple[bool, str]:
    """跑一遍，不让失败打断脚本：返回通过没有、程序打印了什么。"""
    p = subprocess.run([str(g.sys_sim("full", variant)), "--ram", "1M", "--lat", str(lat), str(prog)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return p.returncode == 0, "\n".join(t for t in p.stdout.splitlines() if not t.startswith(("PASS", "FAIL", str(prog))))


def stopwatch(d: str) -> int:
    ok, text = outcome(compiled("stopwatch", ["prog/stopwatch_main.c", f"{d}/stopwatch.c"], d))
    print(text)
    return 0 if ok and print("PASS  stopwatch") is None else 1 if ok else bad("now64() 有时读错")


def shelf_run(source: str) -> dict:
    prog = compiled("shelf", ["prog/shelf_main.c", source], g.digest(source)[:8])
    ok, text = outcome(prog)
    if not ok:
        print(text)
        sys.exit(bad("四个函数里有的结果变了") or 1)
    return g.go_sys(prog, 10)


def ledger(rows: list[tuple[str, dict]]) -> None:
    """几次运行的账本。后四类是平均每条指令丢掉几个周期。"""
    g.grid([["", "周期", "指令", "CPI", *(z for z, _ in perf.GROUPS), "D-cache miss"]]
           + [[zh, f"{r['cycles']:,}", f"{r['insns']:,}", f"{r['cpi']:.2f}", *(f"{x / r['insns']:.2f}" for x in perf.groups(r)), f"{r['dc_miss']:,}"] for zh, r in rows])


def shelf(d: str) -> int:
    r = shelf_run(f"{d}/layout.c")
    ledger([(f"{d}/layout.c 的 total()", r)])
    print(f"D-cache 一共访问了 {r['dc_access']} 次")
    return 0


def layout(d: str) -> int:
    old, new = shelf_run("prog/shelf_base.c"), shelf_run(f"{d}/layout.c")
    ledger([("原来", old), ("现在", new)])
    gain = old["cycles"] / new["cycles"]
    return bad(f"只快到 {gain:.2f} 倍，要 2 倍") if gain < 2 else print(f"PASS  layout：快到 {gain:.2f} 倍，结果没有变") or 0


# ───────────────────────── hunt ─────────────────────────
def slow_core() -> str:
    """慢核和正常的核只差一处，写在 bugs/hunt.txt 里。"""
    name, old, new = (x.strip("\n") for x in (HERE / "bugs/hunt.txt").read_text(encoding="utf-8").split("\n\n")[-1].split("=====\n"))
    return g.variant("hunt", [(name.strip(), old, new)])


def suspect(_: str) -> int:
    v = slow_core()
    g.sys_sim()
    tests = g.sh([str(g.sys_sim("full", v)), "--quiet", "--lat", "1-12", *map(str, g.flow.tests_for({}))]).strip().splitlines()[-1]
    print(f"慢核跑官方测试：{tests.split('（')[0]}\n")
    pairs = g.each(lambda p: (g.go_sys(g.elf(p, "rv32imac"), 10), g.go_sys(g.elf(p, "rv32imac"), 10, variant=v)), perf.ALL)
    rows = [["慢核比正常的核多了", "周期", "慢了", *(z for z, _ in perf.GROUPS), "猜错、miss 的次数"]]
    for p, (a, b) in zip(perf.ALL, pairs):
        more = [y - x for x, y in zip(perf.groups(a), perf.groups(b))]
        same = all(a[k] == b[k] for k in ("branch_wrong", "jump_wrong", "ret_wrong", "ic_miss", "dc_miss"))
        rows.append([p, f"{b['cycles'] - a['cycles']:+,}", f"{100 * (b['cycles'] / a['cycles'] - 1):.1f} %", *(f"{x:+,}" if x else "0" for x in more), "都一样" if same else "不一样"])
    g.grid(rows)
    return 0


def hunt(d: str) -> int:
    path = HERE / d / "hunt.s"
    body = re.search(r"^loop:\n(.*?)^\s*bnez\s+a2, loop", path.read_text(encoding="utf-8"), re.M | re.S)
    if not body:
        return bad("找不到 loop: 到 bnez a2, loop 这一段")
    lines = [t.split("#")[0].strip() for t in body.group(1).splitlines()]
    lines = [t for t in lines if t and not t.endswith(":")]
    if len(lines) > 7:
        return bad(f"循环体里有 {len(lines)} 条，最多 6 条再加上 addi a2")
    prog = compiled("hunt", [f"{d}/hunt.s"], d)
    for v, zh in (("", "正常的核"), (slow_core(), "慢核")):
        ok, text = outcome(prog, v)
        if not ok:
            print(text)
            return bad(f"程序在{zh}上没有跑完")
    a, b = g.go_sys(prog, 10), g.go_sys(prog, 10, variant="hunt")
    ledger([("正常的核", a), ("慢核", b)])
    if a["insns"] < 600:
        return bad("循环太短，至少要执行 600 条指令")
    if a["cpi"] > 1.3:
        return bad(f"正常的核跑它的 CPI 已经是 {a['cpi']:.2f}，混进了别的等待")
    if a["dc_miss"] != b["dc_miss"]:
        return bad("两颗核的 miss 次数不同")
    ratio = b["cycles"] / a["cycles"]
    return bad(f"慢核只多用了 {max(0, round(100 * (ratio - 1)))} % 的周期") if ratio < 1.25 else print(f"PASS  hunt：慢核多用了 {100 * (ratio - 1):.0f} % 的周期") or 0


# ───────────────────────── faster ─────────────────────────
def trap_make(*args: str) -> str:
    """用 cpu/trap 自己的 Makefile，产物放到这里。返回输出；失败就停下。"""
    p = subprocess.run(["make", "-s", "-C", str(g.CPU / "trap"), f"B={g.OUT / 'faster'}", *args], env=g.tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if p.returncode:
        print("\n".join(p.stdout.strip().splitlines()[-14:]))
        sys.exit(bad(f"没有通过：make {' '.join(a for a in args if not a.startswith('DUT='))}") or 1)
    return p.stdout


def depth(*args: str) -> int:
    return int(re.search(r"最长的组合路径：(\d+) 级门", trap_make("depth", *args)).group(1))


def faster(d: str) -> int:
    dut = HERE / d / "faster/core_trap.sv"
    rows, ratio = [["程序", "原来", "现在", "省下"]], []
    sim = g.small_sim("trap", {"core_trap.sv": dut}, f"faster_{d}")
    for p in g.PROGRAMS:
        prog = g.program_for("trap", p)
        try:
            a, b = g.go("trap", prog), g.go("trap", prog, sim=sim)
        except SystemExit as e:
            print("\n".join(str(e).splitlines()[-8:]))
            return bad(f"{p}：改过的核和模拟器不一致")
        ratio.append(b["cycles"] / a["cycles"])
        rows.append([p, f"{a['cycles']:,}", f"{b['cycles']:,}", f"{100 * (1 - ratio[-1]):.1f} %"])
    g.grid(rows)
    mean, slower = perf.geomean(ratio), [p for p, x in zip(g.PROGRAMS, ratio) if x > 1.0]
    print(f"十个程序平均省下 {100 * (1 - mean):.1f} % 的周期")
    if mean > 0.95:
        return bad("要平均省下 5 % 以上")
    if slower:
        return bad(f"有的程序反而慢了：{'、'.join(slower)}")
    old, new = depth(), depth(f"DUT={dut}")
    print(f"最长的路：原来 {old} 级门，现在 {new} 级")
    if new > old:
        return bad("最长的路变长了：省下的周期，会在时钟上还回去")
    for what, args in (("官方测试", ("vsim-rvtests",)), ("机器模式的测试", ("vsim-rvtests", "MAP=platform", "SUITES=rv32mi")), ("带中断的随机程序", ("vsim-random", "N=100", "GENFLAGS=--inject 37", "PLUS=+irq=37", "VSFLAGS=--max 100000"))):
        out = trap_make(*args, f"DUT={dut}")
        print(f"{what}：{out.strip().splitlines()[-1]}")
    print("PASS  faster")
    return 0


if __name__ == "__main__":
    sys.exit(globals()[sys.argv[1]](sys.argv[2]))

#!/usr/bin/env python3
"""全课程回归检查：实验、练习、处理器、SoC、FPGA、文件副本、工具自测。

用法（在课程根目录下）：
    python3 tools/check_labs.py                     全部检查
    python3 tools/check_labs.py --quick             跳过形式验证、布局布线和其他超过约一分钟的检查
    python3 tools/check_labs.py --only cpu,soc      只跑这几组
    python3 tools/check_labs.py --list              只列出要做的检查，不运行

检查分成八组：
    labs       每个 labs/c*/ 目录里 make -s check
    exercises  每道练习：待完成的版本必须不通过它自己的测试，参考答案必须通过
    cpu        三个处理器各跑 make -s check 和 make fv（形式验证的深度取 tools/cpumatrix.py 的 FV_DEPTH）
    soc        make -s check，以及 make -s check SYNC=1
    fpga       make -s gatesim（输出里要有 Hello from C!）和 make -s pnr
    asic       第 17 – 21 章：make -s check、make -s check-ics55、锁存器版寄存器堆的仿真
               （要先 python3 tools/setup.py --pdk 和 --ics55）
    files      几份应当一字不差的副本（同名文件逐对比较）
    tools      tools/tests/ 下的三个测试脚本

每项检查打印一行：PASS / FAIL、名字、秒数；不通过时再打印输出的最后几行。
最后一行是汇总；有任何一项不通过，退出码为 1。
各组共用 build/ 目录，所以请不要同时运行两份本脚本。
"""
from __future__ import annotations

import argparse
import difflib
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import ROOT, tool_env  # noqa: E402

try:
    from cpumatrix import FV_DEPTH  # formal depth per core, shared with the bug matrix
except Exception:  # pragma: no cover - keep working if cpumatrix cannot be imported
    FV_DEPTH = {"rv32_single": 6, "rv32_pipe": 12, "rv32_core": 12}

GROUPS = ["labs", "exercises", "cpu", "soc", "fpga", "asic", "files", "tools"]
CORES = ["rv32_single", "rv32_pipe", "rv32_core"]
TIMEOUT = 30 * 60          # seconds per command
TAIL = 15                  # output lines shown for a failing check

# Same-named files that are allowed to differ: {"path a|path b": "reason"} (paths relative to ROOT).
DIFFERENT_OK: dict = {}

# Copies that must stay identical, besides the ones found by scan_pairs().
KNOWN_PAIRS = [
    ("labs/c06_fsm/uart_tx.sv", "soc/rtl/uart_tx.sv"),
    ("labs/c07_mem/fifo.sv", "labs/c08_verify/fifo.sv"),
]

# Lab targets that take more than about a minute; --quick runs the lab's `check` targets without them.
SLOW_TARGETS: dict = {}                          # e.g. {"labs/c04_arith": ["sim-ksa"]}; nothing is that slow at present

# cpu/ exercise programs: name -> make variables for the run (taken from each file's header comment).
CPU_EXERCISES = {
    "gcd": "",                                             # exercise 10.2, default core rv32_single
    "ex_nop": "CORE=rv32_pipe FORWARD=0 STALL=0 FLUSH=0",  # exercise 12.1
    "ex_syscall": "CORE=rv32_core",                        # exercise 14.1
}


@dataclass
class Check:
    group: str
    name: str
    run: Callable[[], Tuple[bool, str]]
    cmds: List[str] = field(default_factory=list)  # for --list
    slow: bool = False                             # skipped by --quick
    quick_only: bool = False                       # runs only with --quick (stands in for a slow check)


# ── running commands ─────────────────────────────────────────────────────────

def sh(cmd: str, cwd: Path) -> Tuple[int, str]:
    """Run one shell command in cwd; return (exit status, stdout+stderr). Timeout gives status -1."""
    try:
        r = subprocess.run(cmd, shell=True, cwd=cwd, env=tool_env(), stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=TIMEOUT)
        return r.returncode, r.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"").decode("utf-8", "replace")
        return -1, out + f"\n(timeout after {TIMEOUT} s)"


def tail(text: str, n: int = TAIL) -> str:
    lines = text.rstrip().replace(str(ROOT) + "/", "").split("\n")
    return "\n".join(lines[-n:])


def make_check(group: str, name: str, folder: str, cmd: str, must_contain: Optional[str] = None,
               slow: bool = False) -> Check:
    """Command must exit 0 (and print must_contain, if given)."""
    def run() -> Tuple[bool, str]:
        rc, out = sh(cmd, ROOT / folder)
        ok = rc == 0 and (must_contain is None or must_contain in out)
        why = "" if ok or rc != 0 else f"\n(missing in output: {must_contain!r})"
        return ok, f"$ (cd {folder}) {cmd}   rc={rc}\n{tail(out)}{why}"
    return Check(group, name, run, [f"(cd {folder}) {cmd}"], slow)


def exercise_check(name: str, folder: str, todo: str, answer: str, slow: bool = False) -> Check:
    """The unfinished version must fail its test, the reference answer must pass it."""
    def run() -> Tuple[bool, str]:
        rc_t, out_t = sh(todo, ROOT / folder)
        rc_a, out_a = sh(answer, ROOT / folder)
        report = []
        if rc_t == 0:
            report.append(f"unfinished version PASSES its test:\n$ (cd {folder}) {todo}   rc=0\n{tail(out_t)}")
        if rc_a != 0:
            report.append(f"reference answer FAILS:\n$ (cd {folder}) {answer}   rc={rc_a}\n{tail(out_a)}")
        return rc_t != 0 and rc_a == 0, "\n".join(report)
    return Check("exercises", name, run, [f"(cd {folder}) {todo}   [must fail]",
                                          f"(cd {folder}) {answer}   [must pass]"], slow)


# ── the checks of each group ─────────────────────────────────────────────────

def lab_dirs() -> List[Path]:
    return [d for d in sorted((ROOT / "labs").glob("c*")) if (d / "Makefile").is_file()]


def makefile_list(makefile: Path, var: str) -> List[str]:
    m = re.search(rf"^{var}\s*[:?]?=\s*(.*)$", makefile.read_text(encoding="utf-8"), re.M)
    return m.group(1).split() if m else []


def labs_checks() -> List[Check]:
    checks = []
    for d in lab_dirs():
        rel = f"labs/{d.name}"
        slow = SLOW_TARGETS.get(rel, [])
        checks.append(make_check("labs", rel, rel, "make -s check", slow=bool(slow)))
        if slow:
            # --quick: the same targets common.mk's `check` runs, minus the slow ones
            mk = d / "Makefile"
            names = makefile_list(mk, "DESIGNS") + makefile_list(mk, "DEMOS")
            targets = [f"sim-{n}" for n in names] + [f"lint-{n}" for n in makefile_list(mk, "DESIGNS")]
            targets = [t for t in targets if t not in slow]
            quick = make_check("labs", f"{rel} (without {' '.join(slow)})", rel, "make -s " + " ".join(targets))
            quick.quick_only = True
            checks.append(quick)
    return checks


def exercises_checks() -> List[Check]:
    checks = []
    tested = set()   # solution files covered by a check (relative to ROOT)
    for d in lab_dirs():
        rel = f"labs/{d.name}"
        mk = (d / "Makefile").read_text(encoding="utf-8")
        for ex in makefile_list(d / "Makefile", "EXERCISES"):
            if re.search(r"^run-%:", mk, re.M):        # assembly programs (c09): SRC= picks the source
                sol = f"solutions/{ex}.s"
                todo, answer = f"make -s run-{ex}", f"make -s run-{ex} SRC={sol}"
            else:                                      # common.mk: DUT= picks the design file
                sol = f"solutions/{ex}.sv"
                todo, answer = f"make -s sim-{ex}", f"make -s sim-{ex} DUT={sol}"
            tested.add(f"{rel}/{sol}")
            checks.append(exercise_check(f"{rel}/{ex}", rel, todo, answer))
        if re.search(r"^seq-%:", mk, re.M):            # c08 exercise 8.2: seq101.sby tasks todo / answer
            tested.add(f"{rel}/solutions/seq101_fv.sv")
            checks.append(exercise_check(f"{rel}/seq101_fv", rel, "make -s seq-todo", "make -s seq-answer",
                                         slow=True))
        if re.search(r"^cdc-%:", mk, re.M):            # c20 exercise 20.1: the structural check flags bugs/cdc_bad.sv, passes the answer
            tested.add(f"{rel}/solutions/cdc_bad.sv")
            checks.append(exercise_check(f"{rel}/cdc_bad", rel, "make -s cdc-cdc_bad DUT=bugs/cdc_bad.sv STRICT=1",
                                         "make -s cdc-cdc_bad DUT=solutions/cdc_bad.sv STRICT=1"))
    for ex, var in CPU_EXERCISES.items():
        sol = f"prog/solutions/{ex}.s"
        tested.add(f"cpu/{sol}")
        v = f" {var}" if var else ""
        checks.append(exercise_check(f"cpu/{ex}", "cpu", f"make -s run-{ex}{v}", f"make -s run-{ex}{v} SRC={sol}"))
    tested.add("soc/sw/solutions/ex_hex.c")
    checks.append(exercise_check("soc/ex_hex", "soc", "make -s run-ex_hex",
                                 "make -s run-ex_hex SRC=sw/solutions/ex_hex.c"))

    def inventory() -> Tuple[bool, str]:
        """Every file under a solutions/ folder must be tested by one of the checks above."""
        found = []
        for d in lab_dirs() + [ROOT / "cpu" / "prog", ROOT / "soc" / "sw"]:
            found += [str(f.relative_to(ROOT)) for f in sorted((d / "solutions").glob("*")) if f.is_file()]
        missing = [f for f in found if f not in tested]
        return not missing, "solution files without an exercise check:\n" + "\n".join(missing)
    checks.append(Check("exercises", "every solutions/ file is tested", inventory,
                        ["(scan labs/c*/solutions, cpu/prog/solutions, soc/sw/solutions)"]))
    return checks


def cpu_checks() -> List[Check]:
    checks = []
    for core in CORES:
        checks.append(make_check("cpu", f"cpu check {core}", "cpu", f"make -s check CORE={core}", slow=True))
        checks.append(make_check("cpu", f"cpu fv {core} (depth {FV_DEPTH[core]})", "cpu",
                                 f"make fv CORE={core} DEPTH={FV_DEPTH[core]}", slow=True))
    # 第 19 章：转发选择提前一拍算（EARLY_FWD）的版本
    checks.append(make_check("cpu", "cpu check rv32_core EARLY=1", "cpu", "make -s check CORE=rv32_core EARLY=1", slow=True))
    checks.append(make_check("cpu", f"cpu fv rv32_core EARLY=1 (depth {FV_DEPTH['rv32_core']})", "cpu",
                             f"make fv CORE=rv32_core EARLY=1 DEPTH={FV_DEPTH['rv32_core']}", slow=True))
    return checks


def soc_checks() -> List[Check]:
    return [make_check("soc", "soc check", "soc", "make -s check"),
            make_check("soc", "soc check SYNC=1", "soc", "make -s check SYNC=1")]


def fpga_checks() -> List[Check]:
    return [make_check("fpga", "fpga gatesim", "fpga", "make -s gatesim", must_contain="Hello from C!"),
            make_check("fpga", "fpga pnr", "fpga", "make -s pnr", slow=True)]


def asic_checks() -> List[Check]:
    """Chapters 17 – 21: needs the sky130 files from `python3 tools/setup.py --pdk` (and OpenSTA for the sta checks);
    without them the check says so and fails."""
    return [make_check("asic", "asic check", "asic", "make -s check", must_contain="CHECK PASS：asic", slow=True),
            make_check("asic", "asic check-ics55", "asic", "make -s check-ics55", must_contain="CHECK PASS：asic ics55", slow=True),
            make_check("asic", "asic check-sta", "asic", "make -s check-sta", must_contain="CHECK PASS：asic sta", slow=True),
            make_check("asic", "asic sim-rflatch", "asic", "make -s sim-rflatch", must_contain="PASS  regfile_latch"),
            make_check("asic", "asic sim-borrow", "asic", "make -s sim-borrow", must_contain="PASS  borrow"),
            # 第 20 章里用到 sky130 和 OpenSTA 的两处
            make_check("asic", "c20 sta-cross", "labs/c20_cdc", "make -s sta-cross", must_contain="slack (MET)"),
            make_check("asic", "c20 sta-cross ASYNC=1", "labs/c20_cdc", "make -s sta-cross ASYNC=1", must_contain="No paths found"),
            make_check("asic", "c20 sta-reset", "labs/c20_cdc", "make -s sta-reset", must_contain="No paths found"),
            make_check("asic", "c20 sta-reset SYNC=1", "labs/c20_cdc", "make -s sta-reset SYNC=1", must_contain="library recovery time")]


def scan_pairs() -> List[Tuple[str, str]]:
    """Same-named files: cpu/rtl vs labs/c04_arith + labs/c07_mem (top level and solutions/),
    cpu/prog vs anywhere under labs/c09_isa (build/ excluded)."""
    def files(folder: Path, recursive: bool) -> List[Path]:
        it = folder.rglob("*") if recursive else folder.glob("*")
        return [f for f in sorted(it) if f.is_file() and "build" not in f.relative_to(ROOT).parts
                and f.name != ".DS_Store"]

    pairs = []
    rtl_side = []
    for lab in ["labs/c04_arith", "labs/c07_mem"]:
        rtl_side += files(ROOT / lab, False) + files(ROOT / lab / "solutions", False)
    for a in files(ROOT / "cpu" / "rtl", False):
        pairs += [(str(a.relative_to(ROOT)), str(b.relative_to(ROOT))) for b in rtl_side if b.name == a.name]
    isa_side = files(ROOT / "labs" / "c09_isa", True)
    for a in files(ROOT / "cpu" / "prog", True):
        pairs += [(str(a.relative_to(ROOT)), str(b.relative_to(ROOT))) for b in isa_side if b.name == a.name]
    return pairs


def files_checks() -> List[Check]:
    checks = []
    for a, b in KNOWN_PAIRS + scan_pairs():
        def run(a: str = a, b: str = b) -> Tuple[bool, str]:
            pa, pb = ROOT / a, ROOT / b
            if not pa.is_file() or not pb.is_file():
                return False, f"missing: {a if not pa.is_file() else b}"
            ta, tb = pa.read_text(encoding="utf-8"), pb.read_text(encoding="utf-8")
            if ta == tb:
                return True, ""
            diff = list(difflib.unified_diff(ta.splitlines(), tb.splitlines(), a, b, lineterm=""))
            ok_reason = DIFFERENT_OK.get(f"{a}|{b}") or DIFFERENT_OK.get(f"{b}|{a}")
            text = "\n".join(diff[:20]) + ("\n…" if len(diff) > 20 else "")
            if ok_reason:
                return True, f"different, accepted: {ok_reason}"
            return False, "files differ:\n" + text
        checks.append(Check("files", f"{a} = {b}", run, [f"compare {a} {b}"]))
    return checks


def tools_checks() -> List[Check]:
    return [make_check("tools", f"tools/tests/{t}", ".", f"python3 -B tools/tests/{t}")
            for t in ["test_rvasm.py", "test_rvsim.py", "test_widgets.py"]] + \
           [make_check("tools", "tools/check_xrefs.py", ".", "python3 -B tools/check_xrefs.py")]


BUILDERS = {"labs": labs_checks, "exercises": exercises_checks, "cpu": cpu_checks, "soc": soc_checks,
            "fpga": fpga_checks, "asic": asic_checks, "files": files_checks, "tools": tools_checks}


# ── main ─────────────────────────────────────────────────────────────────────

def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="全课程回归检查（见文件开头的说明）")
    ap.add_argument("--only", default=",".join(GROUPS), help="逗号分隔的组名：" + ",".join(GROUPS))
    ap.add_argument("--quick", action="store_true", help="跳过形式验证、布局布线和耗时超过约一分钟的检查")
    ap.add_argument("--list", action="store_true", help="只列出检查，不运行")
    a = ap.parse_args(argv)

    groups = [g.strip() for g in a.only.split(",") if g.strip()]
    bad = [g for g in groups if g not in GROUPS]
    if bad:
        ap.error(f"unknown group(s): {', '.join(bad)}; choose from {','.join(GROUPS)}")
    checks = [c for g in GROUPS if g in groups for c in BUILDERS[g]()]

    if a.list:
        for c in checks:
            mark = "  [skipped by --quick]" if c.slow else "  [only with --quick]" if c.quick_only else ""
            print(f"{c.group:<10} {c.name}{mark}")
            for cmd in c.cmds:
                print(f"{'':<12}{cmd}")
        return 0

    t_all = time.time()
    n_pass = n_fail = n_skip = 0
    for c in checks:
        if c.quick_only and not a.quick:
            continue
        if a.quick and c.slow:
            n_skip += 1
            print(f"SKIP  {c.group:<9} {c.name}", flush=True)
            continue
        t0 = time.time()
        ok, detail = c.run()
        dt = time.time() - t0
        print(f"{'PASS' if ok else 'FAIL'}  {c.group:<9} {c.name:<56} {dt:7.1f} s", flush=True)
        if ok:
            n_pass += 1
        else:
            n_fail += 1
            print("      " + detail.replace("\n", "\n      "), flush=True)
    total = time.time() - t_all
    print(f"\n{'FAIL' if n_fail else 'PASS'}：{n_pass} 项通过，{n_fail} 项不通过"
          f"{f'，{n_skip} 项跳过' if n_skip else ''}，共 {total:.1f} s")
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())

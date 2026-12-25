#!/usr/bin/env python3
"""同一个 FIFO，几种测试办法，量出来的数字：代码行数、编译和运行时间、覆盖率、多少笔抓住每个错误。

    tabbypy3 -B compare/compare.py            全部重量一遍，写 compare/compare.json 和 compare/compare.txt（几分钟）
    tabbypy3 -B compare/compare.py --show     把上次的结果排成表打印
    加 --only time|bugs|cov|formal|loc        只重量一部分，其余沿用上次的

时间有两种：“实际”是墙上的钟走了多久，机器忙的时候会变长；“CPU”是所有进程占用处理器的时间加起来，受别的程序影响小得多。
不过约束求解器是单独的进程，它用的时间没有算进 CPU 一栏。每样量三遍（UVM 编译两遍），取最小的；每次编译之前都先删掉上一次的结果，
否则第二遍 make 发现没有东西要做，量出来的是 0.1 秒。
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime
import io
import json
import os
import re
import resource
import shutil
import statistics
import subprocess
import sys
import time
import tokenize
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from run import SUITE, build, test  # noqa: E402  （run.py 顺便把工具的路径排好了）

LABS = HERE.parents[1]
ROOT = LABS.parent
OOP, UVMLAB = LABS / "oop", LABS / "uvm"
UVM = ROOT / ".tools/uvm/1800.2-2020.3.2"
STORE = HERE / "compare.json"
BUGS = [("A", "lap"), ("B", "full32"), ("C", "push"), ("D", "elseif"), ("E", "zero"), ("F", "timeout")]
VL = "verilator --binary --timing --assert --coverage-user -j 4 -Wno-fatal -Wno-lint -Wno-style -Wno-TIMESCALEMOD --quiet -CFLAGS"
CLASS_TB = "tb/fifo_if.sv tb/fifo_pkg.sv tb/tb_class.sv"
UVM_TB = f"+incdir+{UVM}/src {UVM}/src/uvm_pkg.sv {UVM}/src/dpi/uvm_dpi.cc --top-module tb_fifo -Itb -I../oop/tb"
METHODS = ["plain", "class", "uvm", "cocotb"]
NAMES = {"plain": "普通测试台", "class": "class 分层", "uvm": "UVM", "cocotb": "cocotb"}


def timed(fn) -> tuple[float, float, object]:
    r0, t0 = resource.getrusage(resource.RUSAGE_CHILDREN), time.time()
    out = fn()
    r1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.time() - t0, r1.ru_utime + r1.ru_stime - r0.ru_utime - r0.ru_stime, out


def sh(cmd: str | list[str], cwd: Path) -> str:
    r = subprocess.run(cmd.split() if isinstance(cmd, str) else cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return r.stdout.decode("utf-8", "replace")


def best(fn, times: int = 3) -> dict:
    runs = [timed(fn) for _ in range(times)]
    return {"wall": round(min(r[0] for r in runs), 2), "cpu": round(min(r[1] for r in runs), 2)}


# ── 行数：不算空行，不算注释 ──────────────────────────────────────────────────────

def sv_lines(paths) -> int:
    n = 0
    for p in paths:
        text = re.sub(r"/\*.*?\*/", "", p.read_text(encoding="utf-8"), flags=re.S)
        n += sum(1 for line in text.split("\n") if re.sub(r"//.*", "", line).strip())
    return n


def py_lines(paths) -> int:
    n = 0
    for p in paths:
        rows, start = set(), True                                # start：这一条语句刚开头，这时出现的字符串是说明文字
        for tok in tokenize.generate_tokens(io.StringIO(p.read_text(encoding="utf-8")).readline):
            if tok.type in (tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT):
                start = True
            elif tok.type in (tokenize.COMMENT, tokenize.NL, tokenize.ENDMARKER, tokenize.ENCODING):
                pass
            elif tok.type == tokenize.STRING and start:
                start = False
            else:
                rows.update(range(tok.start[0], tok.end[0] + 1))
                start = False
        n += len(rows)
    return n


def measure_loc() -> dict:
    tb = OOP / "tb"
    return {"plain": sv_lines([OOP / "tb_plain.sv"]),
            "class": sv_lines([*tb.glob("*.svh"), *tb.glob("*.sv")]),
            "uvm": sv_lines([*(UVMLAB / "tb").glob("*.sv*"), tb / "fifo_if.sv", tb / "scene.svh", tb / "coverage.svh"]),
            "cocotb": py_lines([LABS / "cocotb/bench/fifo_env.py", LABS / "cocotb/bench/test_fifo.py"])}


# ── 编译和运行 ───────────────────────────────────────────────────────────────

def compile_cmd(method: str, dut: str, tag: str) -> tuple[str, Path]:
    if method == "plain":
        return f"iverilog -g2012 -s tb_plain -o build/cmp_{tag}.vvp {dut} tb_plain.sv", OOP
    if method == "class":
        return f"{VL} -O0 -Itb --top-module tb_class -Mdir build/cmp_{tag} -o sim {dut} {CLASS_TB}", OOP
    raise ValueError(method)


def compile_uvm() -> str:                                        # 量时间用的是一份 FIFO，不是七份合一
    shutil.rmtree(UVMLAB / "build/cmp_uvm", ignore_errors=True)
    cmd = VL.split() + ["-O0 -DUVM_NO_MALLOC -Wno-deprecated-declarations", "--vpi", *UVM_TB.split(), "-Mdir", "build/cmp_uvm", "-o", "sim",
                        "../oop/fifo.sv", "../oop/tb/fifo_if.sv", "tb/fifo_uvm_pkg.sv", "tb/tb_fifo.sv"]
    return sh(cmd, UVMLAB)


def run_cmd(method: str, tag: str, n: int, seed: int) -> str:
    q = f"+verilator+quiet +verilator+seed+{seed} +verilator+coverage+file+build/cmp_{method}_{tag}_{seed}.dat"
    if method == "plain":
        return sh(f"vvp -n build/cmp_{tag}.vvp +n={n} +seed={seed}", OOP)
    if method == "class":
        return sh(f"build/cmp_{tag}/sim {q} +n={n}", OOP)
    return sh(f"build/cmp_uvm/sim {q} +UVM_NO_RELNOTES +UVM_TESTNAME=base_test +n={n}", UVMLAB)


def measure_time() -> dict:
    out = {}
    good = OOP / "fifo.sv"
    for m in METHODS:
        if m == "cocotb":
            out[m] = {"build": best(lambda: build(good, "fifo", "icarus", {"DEPTH": 16}))}
            d = build(good, "fifo", "icarus", {"DEPTH": 16})[0]
            for n in (10, 10000):
                out[m][f"run{n}"] = best(lambda: test(d, "test_fifo", "fifo", "icarus", ["base_test"], 1, {"N": str(n)}))
            out["cocotb_vl"] = {"build": best(lambda: build(good, "fifo", "verilator", {"DEPTH": 16}))}
            d = build(good, "fifo", "verilator", {"DEPTH": 16})[0]
            for n in (10, 10000):
                out["cocotb_vl"][f"run{n}"] = best(lambda: test(d, "test_fifo", "fifo", "verilator", ["base_test"], 1, {"N": str(n)}))
            continue
        def compile_sv():
            shutil.rmtree(OOP / "build/cmp_fifo", ignore_errors=True)
            return sh(*compile_cmd(m, "fifo.sv", "fifo"))

        out[m] = {"build": best(compile_uvm, 2) if m == "uvm" else best(compile_sv)}
        for n in (10, 10000):
            out[m][f"run{n}"] = best(lambda: run_cmd(m, "fifo", n, 1))
        print(f"  {NAMES[m]} 量完了", flush=True)
    return out


# ── 覆盖率：1000 笔，五个种子 ──────────────────────────────────────────────────

def measure_cov() -> dict:
    out = {}
    for m in METHODS:
        bins = []
        for seed in range(1, 6):
            if m == "cocotb":
                d = LABS / "cocotb/build/icarus_fifo"
                test(d, "test_fifo", "fifo", "icarus", ["base_test"], seed, {"N": "1000"})
                text = (d / "run.log").read_text(encoding="utf-8")
            else:
                text = run_cmd(m, "fifo", 1000, seed)
                if m != "plain":
                    cwd = OOP if m == "class" else UVMLAB
                    text = sh([sys.executable, "-B", str(OOP / "covlist.py"), f"build/cmp_{m}_fifo_{seed}.dat"], cwd)
            bins.append(int(re.search(r"(\d+) / 41 个仓", text).group(1)))
        out[m] = bins
    return out


# ── 抓错误：每个错误换十个种子，最多 2000 笔，记下第几次读出时发现 ───────────────────────

def measure_bugs(seeds: int = 10) -> dict:
    out: dict[str, dict] = {m: {} for m in METHODS}
    sh("make -s build/fifo/sim", UVMLAB)                         # UVM 用七份合一的程序，不必编译六遍
    for no, name in BUGS:
        dut = f"bugs/fifo_{name}.sv"
        for m in ("plain", "class"):
            sh(*compile_cmd(m, dut, f"{m}_{name}"))
        d = build(OOP / dut, "fifo", "icarus", {"DEPTH": 16})[0]

        def one(m: str, seed: int) -> int | None:
            if m == "uvm":
                text = sh(f"build/fifo/sim +verilator+quiet +UVM_NO_RELNOTES +verilator+seed+{seed} +UVM_TESTNAME=base_test +n=2000 +dut=fifo_{name} "
                          f"+verilator+coverage+file+build/cmp_bug_{seed}.dat", UVMLAB)
            elif m == "cocotb":
                text = " ".join(why for _, why in test(d, "test_fifo", "fifo", "icarus", ["base_test"], seed, {"N": "2000"}).values())
            else:
                text = run_cmd(m, f"{m}_{name}", 2000, seed)
            hit = re.search(r"第 (\d+) 次读出", text)
            return int(hit.group(1)) if hit else (2000 if "FAIL" in text or "UVM_FATAL /" in text else None)

        for m in METHODS:
            with cf.ThreadPoolExecutor(1 if m == "cocotb" else 4) as pool:       # cocotb 的结果文件放在同一处，只能一个一个跑
                out[m][no] = list(pool.map(lambda s: one(m, s), range(1, seeds + 1)))
        print(f"  错误 {no} 量完了", flush=True)
    return out


# ── 形式验证和静态检查 ──────────────────────────────────────────────────────────

def measure_formal() -> dict:
    out = {}
    for no, name in [("", "fifo")] + [(no, f"fifo_{b}") for no, b in BUGS]:
        wall, cpu, text = timed(lambda: sh(f"sby -f -d ../build/fv_{name} fifo_fv.sby {name}", HERE))
        verdict = re.search(r"DONE \((\w+)", text)
        if not verdict or verdict.group(1) not in ("PASS", "FAIL"):
            sys.exit(f"FAIL  形式验证没有给出结论（{name}）：\n" + text[-800:])
        at = re.search(r"failed assertion .* step (\d+)", text)
        lint = sh(f"verilator --lint-only -Wall -Wno-DECLFILENAME --quiet {'bugs/' if no else ''}{name}.sv", OOP)
        out[name] = {"no": no, "caught": verdict.group(1) == "FAIL", "step": int(at.group(1)) if at else None, "wall": round(wall, 1), "cpu": round(cpu, 1),
                     "lint": sorted(set(re.findall(r"%(?:Warning|Error)-(\w+)", lint)))}
    return out


# ── 排成表 ──────────────────────────────────────────────────────────────────

def width(s: str) -> int:
    return sum(2 if ord(c) > 0x2E7F else 1 for c in s)


def pad(s: str, n: int) -> str:
    return s + " " * max(0, n - width(s))


def table(d: dict) -> str:
    cols = METHODS
    row = lambda name, cells: "  " + pad(name, 30) + "".join(pad(str(c), 21) for c in cells)         # noqa: E731
    out = [f"同一个 FIFO（深度 16），四种测试台：{d['date']}，{d['host']}", "", row("", [NAMES[m] for m in cols]),
           row("仿真器", ["Icarus", "Verilator", "Verilator", "Icarus"]), row("代码行数（不算注释）", [d["loc"][m] for m in cols]), ""]
    t = d["time"]
    for key, name in (("build", "编译"), ("run10", "跑 10 笔"), ("run10000", "跑 10000 笔")):
        out.append(row(name + "  实际 / CPU，秒", [f"{t[m][key]['wall']:.2f} / {t[m][key]['cpu']:.2f}" for m in cols]))
    if any(t[m]["run10000"]["wall"] > 1.25 * t[m]["run10000"]["cpu"] for m in ("plain", "cocotb")):      # 这两样从头到尾只有一个进程：实际时间比 CPU 时间长得多，就是有别的程序在抢
        out.append("  （量的时候别的程序在抢 CPU：实际时间偏大，这一次只能看 CPU 一栏）")
    v = t["cocotb_vl"]
    out += ["  （cocotb 配 Verilator：编译 {:.2f} / {:.2f}，10 笔 {:.2f} / {:.2f}，10000 笔 {:.2f} / {:.2f}）".format(
        *(v[k][w] for k in ("build", "run10", "run10000") for w in ("wall", "cpu"))), "",
        row("1000 笔覆盖几个仓（共 41）", ["、".join(map(str, d["cov"][m])) for m in cols]), "",
        "  每个错误在第几次读出时发现（十个种子的中位数；括号里是最少和最多。均匀随机的 base 测试，最多 2000 笔。",
        "  各列的差别主要来自随机数：激励的分布是一样的，十个种子的范围也大幅重叠）"]
    for no, _ in BUGS:
        cells = []
        for m in cols:
            got = sorted(x for x in d["bugs"][m][no] if x is not None)
            miss = len(d["bugs"][m][no]) - len(got)
            cells.append((f"{statistics.median(got):.0f}（{got[0]}–{got[-1]}）" if got else "没发现") + (f" 漏 {miss}" if miss and got else ""))
        out.append(row("错误 " + no, cells))
    if "formal" not in d:
        return "\n".join(out) + "\n"
    out += ["", "  另外两种办法，同样六个错误（形式验证的 FIFO 深度取 4，数据 4 位；从复位开始查 20 步之内的全部可能）",
            row("", ["静态检查 -Wall", "形式验证（有界）"])]
    for name, f in d["formal"].items():
        out.append(row("错误 " + f["no"] if f["no"] else "正确的", ["、".join(f["lint"]) or "没有警告",
                                                              (f"第 {f['step']} 步找到反例" if f["caught"] else "20 步之内没有反例") + f"，{f['wall']:.0f} 秒"]))
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    d = json.loads(STORE.read_text(encoding="utf-8")) if STORE.exists() else {}
    if not a.show:
        for lab in (OOP, UVMLAB, LABS / "cocotb"):
            (lab / "build").mkdir(exist_ok=True)
        os.environ["LC_ALL"] = "en_US.UTF-8" if sys.platform == "darwin" else "C.UTF-8"
        todo = {"loc": measure_loc, "time": measure_time, "cov": measure_cov, "bugs": measure_bugs, "formal": measure_formal}
        for key, fn in todo.items():
            if not a.only or key in a.only.split(","):
                print(f"{key} …", flush=True)
                d[key] = fn()
        d["date"] = datetime.date.today().isoformat()
        d["host"] = " ".join((os.uname().sysname, os.uname().machine)) + "，" + sh(["verilator", "--version"], HERE).strip()
        STORE.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        (HERE / "compare.txt").write_text(table(d), encoding="utf-8")
    print(table(d))
    return 0


if __name__ == "__main__":
    sys.exit(main())

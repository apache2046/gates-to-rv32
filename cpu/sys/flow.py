#!/usr/bin/env python3
"""core_sys 的构建与回归脚本；平时通过 Makefile 使用（目标的说明在 Makefile 开头）。

    python3 flow.py build  配置…                       用 Verilator 编译出 build/<配置>/sim
    python3 flow.py sim    配置 程序或选项…              编译好之后运行它，后面的参数原样交给仿真程序
    python3 flow.py tests  配置…                       官方指令测试（按配置的指令集自动挑选）
    python3 flow.py random 配置… [--n N] [--seed S]     随机程序
    python3 flow.py list                               有哪些配置

配置的写法：下面 CONFIGS 里的名字，或者 “名字,参数=值,参数=值”，例如  full,BPRED=2,IC_BYTES=1024 。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from env import tool_env  # noqa: E402

BUILD = HERE / "build"
ISS = ROOT / "iss"
RTL = [f"rtl/{n}.sv" for n in ("sys_pkg", "ram", "rvc", "decode", "alu", "regfile", "muldiv", "bpred", "icache", "fetch", "wbuf",
                               "dcache", "lsu", "csr", "debug", "custom_unit", "core_sys")]
JOBS = int(os.environ.get("JOBS") or 4)             # 同时跑几个
LIB_LOCK = threading.Lock()
BUILD_RECIPE = 1                                    # 改了 build() 里的编译命令就加 1，让旧的产物作废

# 参数的默认值写在 rtl/core_sys.sv 里；这里只写和默认不同的
OFF = dict(M_EXT=0, A_EXT=0, C_EXT=0, U_MODE=0, BPRED=0, IC_BYTES=0, DC_BYTES=0, DC_WBUF=0, FAST_MUL=0, DEBUG=0)
CONFIGS: dict[str, dict[str, int]] = {
    "full": {},                                                                 # 默认：全部打开
    "off": OFF,                                                                 # 全部关掉：RV32I + CSR + trap，直接上总线
    # 在“全关”上各打开一样
    "off_m": {**OFF, "M_EXT": 1},
    "off_fastmul": {**OFF, "M_EXT": 1, "FAST_MUL": 1},
    "off_a": {**OFF, "A_EXT": 1},
    "off_c": {**OFF, "C_EXT": 1},
    "off_u": {**OFF, "U_MODE": 1},
    "off_bp1": {**OFF, "BPRED": 1},
    "off_bp2": {**OFF, "BPRED": 2},
    "off_bp3": {**OFF, "BPRED": 3},
    "off_ic": {**OFF, "IC_BYTES": 4096},
    "off_dc": {**OFF, "DC_BYTES": 4096},
    "off_wt": {**OFF, "DC_BYTES": 4096, "DC_WRITEBACK": 0},
    # 在“全开”上各关掉一样
    "no_m": dict(M_EXT=0),
    "no_a": dict(A_EXT=0),
    "no_c": dict(C_EXT=0),
    "no_u": dict(U_MODE=0),
    "bp0": dict(BPRED=0),
    "bp1": dict(BPRED=1),
    "bp2": dict(BPRED=2),
    "no_ic": dict(IC_BYTES=0),
    "no_dc": dict(DC_BYTES=0, DC_WBUF=0),
    "wt": dict(DC_WRITEBACK=0, DC_WBUF=0),                                      # 写穿，每个 store 都等应答
    "slowmul": dict(FAST_MUL=0),
    "no_debug": dict(DEBUG=0),
    # 写穿 + 写缓冲：坏地址的写不精确，随机程序里就不往坏地址写
    "wt_buf": dict(DC_WRITEBACK=0, DC_WBUF=4),
    "no_dc_buf": dict(DC_BYTES=0, DC_WBUF=4),
    # 古怪的 cache 形状，小到处处冲突
    "tiny": dict(IC_BYTES=128, IC_WAYS=1, IC_LINE_BYTES=8, DC_BYTES=128, DC_WAYS=1, DC_LINE_BYTES=8, BTB_ENTRIES=16, PHT_ENTRIES=256),
    "wide": dict(IC_BYTES=2048, IC_WAYS=4, IC_LINE_BYTES=64, DC_BYTES=1024, DC_WAYS=4, DC_LINE_BYTES=32, BTB_ENTRIES=32, PHT_ENTRIES=256),
    "lopsided": dict(IC_BYTES=512, IC_WAYS=1, IC_LINE_BYTES=64, DC_BYTES=8192, DC_WAYS=1, DC_LINE_BYTES=64, BTB_ENTRIES=64),
    # 自定义指令：占位的单元；会等、有状态的测试单元（见 UNITS）
    "custom": dict(CUSTOM=1),
    "custom_test": dict(CUSTOM=1),
    # 整个程序都在 uncached 区里：取指一个字一个字地来，而且只许取确定要执行的
    "xip": dict(RESET_PC=0x20000000),
    "xip_off": {**OFF, "RESET_PC": 0x20000000},
    "xip_c": {**OFF, "RESET_PC": 0x20000000, "C_EXT": 1},
    "wt_tiny": dict(DC_WRITEBACK=0, DC_WBUF=0, DC_BYTES=256, DC_WAYS=2, DC_LINE_BYTES=16, IC_BYTES=256, IC_WAYS=2, IC_LINE_BYTES=16),
}


# 这些配置把 rtl/custom_unit.sv 换成 tb/<名字>.sv，ISS 里的样子换成 tb/<名字>.h
UNITS = {"custom_test": "custom_test"}


def parse(text: str) -> tuple[str, dict[str, int]]:
    """“full,BPRED=2” → (能当目录名的名字, 参数表)"""
    base, *extra = text.split(",")
    if base not in CONFIGS:
        raise SystemExit(f"没有 {base} 这个配置；有：{' '.join(CONFIGS)}")
    params = dict(CONFIGS[base])
    for item in extra:
        key, _, value = item.partition("=")
        params[key] = int(value, 0)
    return "-".join([base] + [e.replace("=", "") for e in extra]), params


def isa_of(params: dict[str, int]) -> str:
    letters = "".join(ch for ch, key in (("m", "M_EXT"), ("a", "A_EXT"), ("c", "C_EXT"), ("u", "U_MODE")) if params.get(key, 1))
    return f"rv32i{letters}_zicsr_zifencei_zicntr"


def run(cmd: list[str], log: Path | None = None, cwd: Path = HERE) -> subprocess.CompletedProcess:
    p = subprocess.run(cmd, cwd=cwd, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if log:
        log.write_text(p.stdout, encoding="utf-8")
    return p


def libiss() -> Path:
    """指令集模拟器编译成的库。还没有编译过，或者 iss/ 里的源文件改过，就在这里补上。"""
    with LIB_LOCK:
        p = run(["make", "-s", "-C", str(ISS), "all"]) if (ISS / "Makefile").exists() else None
    if p and p.returncode:
        raise SystemExit(p.stdout)
    return ISS / "build/libiss.a"


def rtl_files(bug: str = "", text: str = "full") -> list[str]:
    """bug = 'dcache__xyz'：用 bugs/dcache__xyz.sv 顶替 rtl/dcache.sv。
    CUSTOM = 0 时用不到 custom_unit.sv，不列进去：这样改它的内容，不会让别的配置跟着重新编译"""
    if not bug:
        unit = f"tb/{UNITS[text.split(',')[0]]}.sv" if text.split(",")[0] in UNITS else "rtl/custom_unit.sv"
        return [unit if f == "rtl/custom_unit.sv" else f for f in RTL if f != "rtl/custom_unit.sv" or parse(text)[1].get("CUSTOM")]
    victim = f"rtl/{bug.split('__')[0]}.sv"
    if victim not in RTL or not (HERE / f"bugs/{bug}.sv").exists():
        raise SystemExit(f"没有 bugs/{bug}.sv，或者它顶替不了谁")
    return [f"bugs/{bug}.sv" if f == victim else f for f in rtl_files("", text)]


def build(text: str, trace: bool = False, cover: bool = False, bug: str = "", fast: bool = False, netlist: Path | None = None) -> Path:
    name, params = parse(text)
    tag = name + ("+trace" if trace else "") + ("+cover" if cover else "") + ("+fast" if fast else "") + (f"+{bug}" if bug else "")
    tag += "+netlist" if netlist else ""
    out = BUILD / tag
    sources = [str(netlist)] if netlist else rtl_files(bug, text) + (["tb/cover_sys.sv"] if cover else [])
    model = [UNITS.get(text.split(",")[0], "custom_model") + ".h"] if params.get("CUSTOM") else []
    benches = [HERE / "tb" / n for n in ["sim_sys.cpp", "busmodel.h", "randprog.h", "debugtest.h", *model]]
    lib = libiss()
    # 源文件和参数都没有变，就不用重新编译
    h = hashlib.sha256(repr((sorted(params.items()), sources, trace, cover, fast, BUILD_RECIPE)).encode())
    for f in [HERE / s for s in sources] + benches + [lib, ISS / "lockstep.h", ISS / "rv32.h"]:
        h.update(f.read_bytes())
    stamp, sim = out / "stamp", out / "sim"
    if sim.exists() and stamp.exists() and stamp.read_text() == h.hexdigest():
        return sim
    out.mkdir(parents=True, exist_ok=True)
    stamp.unlink(missing_ok=True)
    posted = params.get("DC_WBUF", 4) != 0 and (params.get("DC_BYTES", 4096) == 0 or params.get("DC_WRITEBACK", 1) == 0)
    defs = [f'-DISA=\\"{isa_of(params)}\\"', f"-DPOSTED_WRITES={int(posted)}", f"-DWRITEBACK={params.get('DC_WRITEBACK', 1)}",
            f"-DRESET_PC={params.get('RESET_PC', 0x80000000)}u"] + [f'-DCUSTOM=1 -DCUSTOM_MODEL=\\"{m}\\"' for m in model] + (["-DTRACE"] if trace else []) + (["-DCOVER"] if cover else [])
    cmd = ["verilator", "--cc", "--exe", "--build", "-j", str(max(1, JOBS // 2)), "-O3", "--noassert", "-Wno-fatal", "-Wno-UNUSEDSIGNAL", "-Wno-UNUSEDPARAM",
           "--top-module", "core_sys", "-Mdir", str(out / "obj"), "-o", str(sim)]
    # 没有复位的寄存器和 RAM，仿真开始时填随机数；只有要赶速度的版本才填 0
    cmd += ["--x-assign", "fast", "--x-initial", "fast"] if fast else ["--x-assign", "unique", "--x-initial", "unique"]
    cmd += ["--trace-vcd"] if trace else []
    if netlist:                                                                 # 网表里参数已经定死；工具写出来的代码不讲究风格
        cmd += ["-Wno-lint", "-Wno-style", "-Wno-UNOPTFLAT"]
    else:
        cmd += [f"-G{k}={literal(v)}" for k, v in params.items()]
    cmd += sources + [str(benches[0]), str(lib)]
    cmd += ["-CFLAGS", f"-std=c++17 -O2 -I{ISS} -I{HERE / 'tb'} " + " ".join(defs), "-MAKEFLAGS", "OPT_FAST=-O2 OPT_SLOW=-O1"]
    p = run(cmd, out / "build.log")
    if p.returncode or not sim.exists():
        raise SystemExit(f"{tag}：编译失败，完整输出在 {out / 'build.log'}\n" + "\n".join(p.stdout.splitlines()[-40:]))
    warnings = [t for t in p.stdout.splitlines() if t.startswith("%Warning")]
    if warnings:
        print(f"{tag}：编译有 {len(warnings)} 条警告，例如 {warnings[0]}")
    stamp.write_text(h.hexdigest())
    return sim


def tests_for(params: dict[str, int]) -> list[Path]:
    if params.get("RESET_PC", 0x80000000) != 0x80000000:                        # 官方测试是按这个地址链接的
        return []
    base = ROOT / "cpu/tests/hex/platform"
    suites = ["rv32ui", "rv32mi"] + [s for s, key in (("rv32um", "M_EXT"), ("rv32ua", "A_EXT"), ("rv32uc", "C_EXT")) if params.get(key, 1)]
    files = [f for s in suites for f in sorted((base / s).glob("*.hex")) if f.stem != "ma_data"]       # ma_data 要求硬件支持不对齐
    if all(params.get(k, 1) for k in ("M_EXT", "A_EXT", "C_EXT", "U_MODE")):
        files += sorted((base / "course").glob("*.hex"))
    return files


def parallel(jobs: list, workers: int = JOBS) -> list:
    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(lambda job: job(), jobs))


def cmd_tests(names: list[str], extra: list[str]) -> int:
    def one(text: str) -> tuple[str, int, str]:
        sim = build(text)
        p = run([str(sim), "--quiet", *extra, *map(str, tests_for(parse(text)[1]))])
        return text, p.returncode, p.stdout.strip()
    bad = 0
    names = [t for t in names if tests_for(parse(t)[1])]
    for text, rc, out in parallel([lambda t=t: one(t) for t in names]):
        print(f"{'ok  ' if rc == 0 else 'FAIL'} {text:<14} {out if rc else out.splitlines()[-1]}", flush=True)
        bad += rc != 0
    return 1 if bad else 0


def cmd_random(names: list[str], n: int, seed: int, extra: list[str], mode: str = "--random") -> int:
    share = max(1, n // JOBS) if len(names) == 1 else n
    pieces = [(t, seed + i * share) for t in names for i in range(JOBS if len(names) == 1 else 1)]
    for t in names:                                                             # 先编译，免得几个线程同时编译同一个配置
        build(t)

    def one(text: str, first: int) -> tuple[str, int, str]:
        p = run([str(build(text)), mode, str(share), "--seed", str(first), *extra])
        return text, p.returncode, p.stdout.strip()
    bad = 0
    for text, rc, out in parallel([lambda t=t, s=s: one(t, s) for t, s in pieces]):
        print(f"{'ok  ' if rc == 0 else 'FAIL'} {text:<14} {out if rc else out.splitlines()[-1]}", flush=True)
        bad += rc != 0
    return 1 if bad else 0


def cmd_lint(names: list[str]) -> int:
    """默认配置一条警告都不许有；别的配置里，关掉的功能会留下用不到的信号，那一类警告不算"""
    def one(text: str) -> tuple[str, int, str]:
        params = parse(text)[1]
        cmd = ["verilator", "--lint-only", "-Wall", "-Wno-DECLFILENAME", "--quiet", "--top-module", "core_sys"]
        if params:
            cmd += ["-Wno-UNUSEDSIGNAL", "-Wno-UNUSEDPARAM"]
        p = run(cmd + [f"-G{k}={v}" for k, v in params.items()] + rtl_files("", text))
        return text, p.returncode, p.stdout.strip()
    bad = 0
    results = parallel([lambda t=t: one(t) for t in names or list(CONFIGS)])
    for text, rc, out in results:
        if rc or out:
            print(f"FAIL {text}\n{out}")
            bad += 1
    print(f"{'FAIL' if bad else 'PASS'}  静态检查：{len(results)} 种配置，{bad} 种有警告")
    return 1 if bad else 0


def cmd_rvc() -> int:
    out = BUILD / "rvc"
    out.mkdir(parents=True, exist_ok=True)
    sim = out / "sim"
    p = run(["verilator", "--cc", "--exe", "--build", "--top-module", "rvc", "-Wno-fatal", "-Mdir", str(out / "obj"), "-o", str(sim),
             "rtl/sys_pkg.sv", "rtl/rvc.sv", str(HERE / "tb/rvc_all.cpp"), str(libiss()), "-CFLAGS", f"-std=c++17 -O2 -I{ISS}"],
            out / "build.log")
    if p.returncode:
        print(p.stdout)
        return 1
    p = run([str(sim)])
    print(p.stdout, end="")
    return p.returncode


def cmd_matrix(n: int, seed: int) -> int:
    """每种配置：官方测试（latency 1、随机时序各一遍），n / 4 个随机程序，n / 20 个定向的程序"""
    names = list(CONFIGS)
    for sim in parallel([lambda t=t: build(t) for t in names]):
        pass
    bad = cmd_tests(names, ["--lat", "1"])
    bad |= cmd_tests(names, ["--lat", "1-12", "--busy", "0.3", "--gap", "0.3"])
    bad |= cmd_random(names, max(1, n // 4), seed, [])
    bad |= cmd_random(names, max(1, n // 20), seed, ["--every-kind"])
    return bad


def cover_names() -> dict[int, str]:
    """tb/cover_sys.sv 里每种情形两行：“//:: 名字”，然后是 “c[编号] = 条件;”"""
    text = (HERE / "tb/cover_sys.sv").read_text(encoding="utf-8")
    names = {int(n): title for title, n in re.findall(r"^ +//:: (.+)\n +c\[(\d+)\]", text, re.M)}
    if len(names) != len(re.findall(r"^ +c\[\d+\] *=", text, re.M)):
        raise SystemExit("tb/cover_sys.sv：有的情形没有名字，或者编号重复")
    return names


def cmd_cover(names: list[str], n: int, seed: int, extra: list[str]) -> int:
    titles = cover_names()
    table: dict[str, list[int]] = {}
    for text in names:
        sim = build(text, cover=True)
        share = max(1, n // JOBS)
        runs = [["--random", str(share), "--seed", str(s)] for s in range(seed, seed + JOBS * share, share)]
        runs += [["--debug", str(max(1, n // 8)), "--every-kind"], ["--random", str(max(1, n // 8)), "--every-kind"]]
        outs = parallel([lambda r=r: run([str(sim), *r, *extra]) for r in runs])
        total: list[int] = []
        for p in outs:
            if p.returncode:
                print(p.stdout)
                return 1
            seen = [int(v) for v in p.stdout.split("COVER ")[1].split()]
            total = [a + b for a, b in zip(total or [0] * len(seen), seen)]
        table[text] = total
        print(f"{text}：{JOBS * share} 个随机程序，{2 * max(1, n // 8)} 个定向的程序（一半带调试器）")
    print(" " * 4 + "".join(f"{t:>12}" for t in table) + "    情形")
    holes = 0
    for i, title in sorted(titles.items()):
        row = [table[t][i] for t in table]
        holes += max(row) == 0
        print(f"{i:>3} " + "".join(f"{v:>12}" for v in row) + f"    {title}" + ("      ← 从来没有出现" if max(row) == 0 else ""))
    print(f"{'PASS' if not holes else 'FAIL'}  {len(titles)} 种情形，{holes} 种从来没有出现")
    return 1 if holes else 0


def literal(v: int) -> str:
    """地址的最高位是 1，写成十进制就超出 32 位有符号数了"""
    return str(v) if v < 1 << 31 else f"32'h{v:08x}"


def chparams(params: dict[str, int], top: str) -> str:
    return f"chparam {' '.join(f'-set {k} {literal(v)}' for k, v in params.items())} {top};" if params else ""


# ── 综合：和 cpu/tb/fpga.py、asic/ 用同样的芯片、库和配方，所以能和别的核直接比 ──
PNR = ["nextpnr-ecp5", "--25k", "--package", "CABGA256", "--speed", "6", "--lpf-allow-unconstrained", "--freq", "50", "--timing-allow-fail"]


def ecp5(text: str, seeds: int = 3) -> dict:
    """放进 ECP5-25。外壳 tb/synth_sys.sv 自己占的资源已经减掉；频率取几个种子的中位数"""
    def synth(name: str, params: dict[str, int], files: list[str]) -> Path:
        base = BUILD / f"ecp5_{name}"
        files = [*files, "tb/synth_sys.sv"]
        h = hashlib.sha256(repr((sorted(params.items()), PNR)).encode())
        for f in files:
            h.update((HERE / f).read_bytes())
        stamp = base.with_suffix(".stamp")
        if stamp.exists() and stamp.read_text() == h.hexdigest():
            return base
        for old in BUILD.glob(f"ecp5_{name}_s*.log"):
            old.unlink()
        p = run(["yosys", "-q", "-p", f"read_verilog -sv {' '.join(files)}; {chparams(params, 'synth_sys')} synth_ecp5 -top synth_sys -json {base}.json"],
                base.with_suffix(".yosys.log"))
        if p.returncode:
            raise SystemExit(f"{name}：综合没有成功\n{p.stdout[-2000:]}")
        stamp.write_text(h.hexdigest())
        return base

    def place(base: Path, seed: int) -> str:
        log = base.with_name(f"{base.name}_s{seed}.log")
        if not log.exists():
            part = log.with_suffix(".part")
            p = run([*PNR, "--json", f"{base}.json", "--seed", str(seed)], part)
            if p.returncode:
                raise SystemExit(f"{base.name}：布局布线没有成功\n{p.stdout[-1500:]}")
            part.replace(log)
        return log.read_text(encoding="utf-8")

    def used(log: str) -> dict[str, int]:
        return {m.group(1): int(m.group(2)) for m in re.finditer(r"(\w+):\s+(\d+)/\s*\d+\s+\d+%", log)}
    BUILD.mkdir(exist_ok=True)
    name, params = parse(text)
    shell = used(place(synth("shell", {"EMPTY": 1}, rtl_files()), 1))
    base = synth(name, params, rtl_files("", text))
    logs = parallel([lambda s=s: place(base, s) for s in range(1, seeds + 1)], min(3, JOBS))
    use = used(logs[0])
    mhz = sorted(float(re.findall(r"Max frequency for clock.*?: ([\d.]+) MHz", log)[-1]) for log in logs)
    out = {"config": text, "mhz": mhz[len(mhz) // 2], "mhz_all": mhz}
    for key, cell in (("lut", "TRELLIS_COMB"), ("ff", "TRELLIS_FF"), ("lutram", "TRELLIS_RAMW"), ("bram", "DP16KD"), ("dsp", "MULT18X18D")):
        out[key] = use.get(cell, 0) - shell.get(cell, 0)
    return out


def critical_path(text: str) -> str:
    """频率居中的那次布局里最长的路径，按经过的信号写出来"""
    base = BUILD / f"ecp5_{parse(text)[0]}"
    rows = []
    for log in sorted(BUILD.glob(f"{base.name}_s*.log")):
        body = log.read_text(encoding="utf-8")
        rows.append((float(re.findall(r"Max frequency for clock.*?: ([\d.]+) MHz", body)[-1]), body))
    mhz, body = sorted(rows)[len(rows) // 2]
    part = body[body.rfind("Critical path report for clock"):]
    part = part[:part.find("Critical path report", 10)] if part.find("Critical path report", 10) > 0 else part
    lines = [f"{text}：最长的路径（{mhz:.1f} MHz 的那次）"]
    for m in re.finditer(r"^\s*(?:Info:\s*)?(clk-to-q|logic|routing|setup)\s+([\d.]+)\s+([\d.]+)\s+(?:Source|Net|Setup)\s+(\S+)", part, re.M):
        lines.append(f"  {m.group(1):<9} {m.group(2):>6} {m.group(3):>7}  {m.group(4)}")
    return "\n".join(lines)


def sky130(text: str, recipe: str = "speed") -> dict:
    """asic/ 的流程（tools/asic.py）；存储器不摊成触发器，单独列出"""
    cmd = [sys.executable, "-B", str(ROOT / "tools/asic.py"), "synth", "core_sys", "--recipe", recipe, "--json"]
    for k, v in parse(text)[1].items():
        cmd += ["--set", f"{k}={v}"]
    p = run(cmd, cwd=ROOT)
    if p.returncode:
        raise SystemExit(f"{text}：sky130 综合没有成功\n{p.stdout[-2000:]}")
    s = json.loads(p.stdout[p.stdout.index("{"):])
    return {"config": text, "raw": s}


def cmd_synth(names: list[str], seeds: int) -> int:
    print(f"{'配置':<24}{'LUT':>8}{'触发器':>8}{'LUT RAM':>8}{'块 RAM':>7}{'DSP':>5}{'MHz':>8}   各个种子")
    for text in names:
        r = ecp5(text, seeds)
        print(f"{text:<26}{r['lut']:>8}{r['ff']:>10}{r['lutram']:>9}{r['bram']:>9}{r['dsp']:>5}{r['mhz']:>8.1f}   {'、'.join(f'{f:.1f}' for f in r['mhz_all'])}", flush=True)
        print(critical_path(text), flush=True)
    return 0


def cmd_netlist(names: list[str]) -> int:
    """Yosys 读进去的和 Verilator 仿真的是不是同一个设计？让 Yosys 把读到的写成一份平铺的 Verilog，再用同一套测试跑它"""
    bad = 0
    for text in names:
        name, params = parse(text)
        out = BUILD / f"{name}+netlist"
        out.mkdir(parents=True, exist_ok=True)
        net = out / "core_sys_net.v"
        # 读进来、展平、优化、认出 RAM，然后写出来。不拆成门，RAM 也保持成数组：要查的是“读得对不对”，
        # 拆成门以后有几十万行，编译要好几分钟
        script = (f"read_verilog -sv {' '.join(rtl_files('', text))}; {chparams(params, 'core_sys')} hierarchy -check -top core_sys; "
                  f"proc; flatten; opt -full; wreduce; peepopt; opt_clean; memory -nomap; opt -full; write_verilog -noattr {net}")
        p = run(["yosys", "-q", "-p", script], out / "yosys.log")
        if p.returncode:
            print(f"FAIL {text}：Yosys 出错\n{p.stdout[-3000:]}")
            return 1
        sim = build(text, netlist=net)
        for what, cmd in (("官方测试", ["--quiet", *map(str, tests_for(params))]), ("随机程序", ["--random", "300"])):
            p = run([str(sim), *cmd])
            print(f"{'ok  ' if p.returncode == 0 else 'FAIL'} {text} 的网表，{what}：{p.stdout.strip().splitlines()[-1] if p.stdout.strip() else ''}", flush=True)
            bad += p.returncode != 0
    return 1 if bad else 0


FV_LEAST = 15


def cmd_fv(depth: int, bug: str = "") -> int:
    """形式验证。规范和运行脚本是公用的（cpu/tb/rv_spec.sv、fv.py），环境是自己的（fv/fv_sys.sv）。
    最少要看 15 个周期：没有 cache 时取一条指令至少两个周期，第一条指令最早在第 8 个周期退休，“store 之后读回来”最早要到第 14 个
    （cover 模式量出来的）。周期少了照样会打印 PASS，却什么也没有证明"""
    if depth < FV_LEAST:
        raise SystemExit(f"--depth 至少是 {FV_LEAST}：再短的话，该检查的事情还没有发生")
    BUILD.mkdir(exist_ok=True)
    files = rtl_files(bug)
    tag = f"_{bug}" if bug else ""
    bad = 0
    for mode, bpred, d in (("cover", 0, FV_LEAST + 3), ("bmc", 0, depth), ("bmc", 2, depth)):
        if bug and mode == "cover":
            continue
        p = run([sys.executable, "-B", "../tb/fv.py", "--files", " ".join(files), "--env", str(HERE / "fv/fv_sys.sv"),
                 f"--defs=-DFV_BPRED={bpred}", "--mode", mode, "--depth", str(d), "--name", f"fv_sys{tag}_{mode}_bp{bpred}", "--engine", "smtbmc bitwuzla"])
        print(p.stdout, end="", flush=True)
        bad += p.returncode != 0
    return 1 if bad else 0


def bug_table() -> list[tuple[str, str, str, str]]:
    sys.path.insert(0, str(HERE / "bugs"))
    import make as bugs  # noqa: PLC0415
    bugs.generate()
    return [(number, name, why, config or "full") for number, name, _, _, why, config in bugs.BUGS]


def cmd_bugs(only: list[str]) -> int:
    """每个植入的错误，依次用几道测试去抓；记下抓没抓住，随机测试还记下跑到第几个程序才抓住"""
    table = [row for row in bug_table() if not only or row[0] in only or row[1] in only]
    if not table:
        raise SystemExit(f"清单里没有 {' '.join(only)}；python3 bugs/make.py --list 看有哪些")

    def first(out: str, seed: int) -> str:
        m = re.search(r"FAIL  种子 (\d+)", out)
        return f"第 {int(m.group(1)) - seed + 1} 个" if m else "抓住"

    def one(number: str, name: str, why: str, config: str) -> tuple[str, str, str, list[str]]:
        sim = str(build(config, bug=name))
        files = [str(f) for f in tests_for(parse(config)[1])]
        cells = []
        for cmd in (["--quiet", "--lat", "1", *files], ["--quiet", "--lat", "1-12", "--busy", "0.3", "--gap", "0.3", *files]):
            p = run([sim, "--max", "20000000", *cmd])                    # 有的错误让程序永远等下去：每个测试都要有时限
            m = re.search(r"FAIL  \S*/([\w-]+)\.hex", p.stdout)
            cells.append("" if p.returncode == 0 else m.group(1) if m else "抓住")
        for cmd in (["--random", "400", "--no-irq"], ["--random", "400"], ["--debug", "150"], ["--random", "50", "--every-kind"]):
            p = run([sim, *cmd])
            cells.append("" if p.returncode == 0 else first(p.stdout, 1))
        print(f"  {number} {name}：{'抓住' if any(cells) else '没有抓住'}", file=sys.stderr, flush=True)
        return number, name, why, cells
    for config in {row[3] for row in table}:                                    # 先确认没有错误的版本是能通过的
        if cmd_tests([config], ["--lat", "1"]):
            return 1
    rows = parallel([lambda r=r: one(*r) for r in table])
    lines = [f"{'编号':<4} {'文件':<26} 官方测试 | 官方测试，随机时序 | 随机程序，无中断 | 随机程序 | 调试口 | 定向程序 | 错在哪"]
    missed = 0
    for number, name, why, cells in rows:
        missed += not any(cells)
        lines.append(f"{number:<4} {name:<26} " + " | ".join(c or "—" for c in cells) + f" | {why}" + ("" if any(cells) else "      ← 没有一道抓得住"))
    lines.append(f"{'PASS' if not missed else 'FAIL'}  植入 {len(rows)} 个错误，{len(rows) - missed} 个被抓住")
    print("\n".join(lines))
    if not only:
        (HERE / "results").mkdir(exist_ok=True)
        (HERE / "results/bugs.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 1 if missed else 0


def cmd_linux(names: list[str], extra: list[str]) -> int:
    """启动 Linux：登录、执行几条命令、关机，每条退休的指令都和 ISS 对照。镜像、剧本、检查都用 tools/setup_linux.py 的。
    --raw：用原样的内核。它漏了一条 fence.i（见 linux_fix.py），在有 cache 的核上会跑飞；默认先补上。
    完整的输出留在 results/linux.txt（原样的内核：results/linux_raw.txt）"""
    sys.path.insert(0, str(ROOT / "tools"))
    import setup_linux as image  # noqa: PLC0415
    raw = "--raw" in extra
    extra = [x for x in extra if x != "--raw"]
    out = BUILD / "linux"
    out.mkdir(parents=True, exist_ok=True)
    flat, play = out / ("raw.bin" if raw else "linux.bin"), out / "play.txt"
    part = flat.with_name(f"{flat.stem}-{os.getpid()}.bin")                     # 几个人同时跑的时候，不要互相踩
    p = run([sys.executable, "-B", str(ROOT / "tools/setup_linux.py"), "--flat", str(part), "--ram", "64M"])
    if not p.returncode and part.exists() and not raw:
        p = run([sys.executable, "-B", str(HERE / "linux_fix.py"), str(part)])
    if p.returncode or not part.exists():
        print(f"FAIL  没有做出 Linux 的镜像：\n{p.stdout}")
        return 1
    part.replace(flat)
    play.write_text("".join(f"< {wait}\n> {command}\n" for wait, command, _ in image.SESSION), encoding="utf-8")

    def one(text: str) -> bool:
        name = parse(text)[0] + ("-raw" if raw else "")
        sim = build(f"{text},RESET_PC={image.START:#x}", fast=True)
        cmd = [str(sim), "--ram", "64M", "--pc", hex(image.START), "--script", str(play), "--perf", "--json", str(out / f"{name}.json"),
               *(extra or ["--lat", "10"]), str(flat)]
        log = out / f"{name}.log"                                               # 边跑边写，等不及可以先看
        with open(log, "w", encoding="utf-8") as f:
            rc = subprocess.run(cmd, cwd=HERE, env=tool_env(), stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT).returncode
        output = log.read_text(encoding="utf-8", errors="replace").replace("\r", "")
        missing, at = [], 0
        for _, command, answer in image.SESSION:                                # 每条命令的回答要按次序出现
            asked = output.find(command, at)
            found = output.find(answer, asked) if asked >= 0 else -1
            if found < 0:
                missing.append(command)
            else:
                at = found
        trouble = [w for w in image.TROUBLE if w in output]
        good = rc == 0 and not missing and not trouble
        if text == "full":
            save = HERE / "results" / ("linux_raw" if raw else "linux")
            save.parent.mkdir(exist_ok=True)
            save.with_suffix(".txt").write_text(output.replace(f"{HERE}/", ""), encoding="utf-8")
            if good:
                save.with_suffix(".json").write_text((out / f"{name}.json").read_text(), encoding="utf-8")
        tail = output.splitlines()[-24:] if not good else [x for x in output.splitlines() if re.match("剧本|PASS|  .*(周期，|CPI|猜错|miss)", x)]
        print(f"{'PASS' if good else 'FAIL'}  Linux，配置 {text}" + (f"，没有等到：{missing}" if missing else "") + (f"，输出里有：{trouble}" if trouble else ""))
        print("\n".join("      " + x for x in tail) + f"\n      完整的输出：{log}", flush=True)
        return good
    return 0 if all(parallel([lambda x=x: one(x) for x in names or ["full"]])) else 1


def cmd_check() -> int:
    """平时的回归。每一步打印自己的结论，最后一行是总的结论"""
    steps = [("静态检查", lambda: cmd_lint([])),
             ("压缩指令，穷举", cmd_rvc),
             ("官方测试", lambda: cmd_tests(["full", "off", "off_fastmul", "no_c", "tiny"], ["--lat", "1-12", "--busy", "0.3", "--gap", "0.3"])),
             ("随机程序", lambda: cmd_random(["full", "tiny", "wide", "wt_buf", "no_dc", "off_c", "slowmul", "bp1",
                                                "custom", "custom_test", "xip", "xip_c"], 150, 1, [])),
             ("定向程序", lambda: cmd_random(["full", "xip", "xip_c", "off_c", "no_ic"], 50, 1, ["--every-kind"])),
             ("情形覆盖", lambda: cmd_cover(["full", "tiny", "no_dc", "wt_buf", "custom_test", "xip"], 400, 1, [])),
             ("调试口", lambda: cmd_random(["full"], 200, 1, [], "--debug")),
             ("网表", lambda: cmd_netlist(["full"]))]
    failed = []
    for name, step in steps:
        print(f"── {name}", flush=True)
        if step():
            failed.append(name)
    print(f"CHECK {'FAIL：' + '、'.join(failed) if failed else 'PASS'}：core_sys")
    return 1 if failed else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["build", "sim", "tests", "random", "debug", "list", "lint", "rvc", "matrix", "cover", "fv", "netlist", "bugs", "synth",
                                       "linux", "check"])
    ap.add_argument("names", nargs="*")
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--wave", action="store_true", help="编译成能写波形的版本")
    ap.add_argument("--fast", action="store_true")
    ap.add_argument("--bug", default="")
    ap.add_argument("--depth", type=int, default=FV_LEAST, help="形式验证看多少个周期")
    ap.add_argument("--seeds", type=int, default=3, help="布局布线用几个种子")
    a, extra = ap.parse_known_args()
    if a.action == "list":
        for name, params in CONFIGS.items():
            print(f"{name:<12} {isa_of(params):<38} {' '.join(f'{k}={v}' for k, v in params.items())}")
        return 0
    if a.action == "build":
        for sim in parallel([lambda t=t: build(t, a.wave, False, a.bug, a.fast) for t in a.names]):
            print(sim)
        return 0
    if a.action == "sim":
        sim = build(a.names[0], a.wave, False, a.bug, a.fast)
        p = run([str(sim), *a.names[1:], *extra], cwd=HERE)
        print(p.stdout, end="")
        return p.returncode
    if a.action == "lint":
        return cmd_lint(a.names)
    if a.action == "cover":
        return cmd_cover(a.names or ["full"], a.n, a.seed, extra)
    if a.action == "fv":
        return cmd_fv(a.depth, a.bug)
    if a.action == "linux":
        return cmd_linux(a.names, extra)
    if a.action == "check":
        return cmd_check()
    if a.action == "synth":
        return cmd_synth(a.names or ["full"], a.seeds)
    if a.action == "netlist":
        return cmd_netlist(a.names or ["full"])
    if a.action == "bugs":
        return cmd_bugs(a.names)
    if a.action == "rvc":
        return cmd_rvc()
    if a.action == "matrix":
        return cmd_matrix(a.n, a.seed)
    if a.action == "tests":
        return cmd_tests(a.names or ["full"], extra)
    return cmd_random(a.names or ["full"], a.n, a.seed, extra, "--debug" if a.action == "debug" else "--random")


if __name__ == "__main__":
    sys.exit(main())

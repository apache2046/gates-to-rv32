"""量具：编译程序，编译七种仿真器，运行，把结果存起来。perf.py 的每张表、judge.py 的每道检查都用它。

结果记在 build/perf.json，钥匙是仿真器、程序和参数的内容：源文件一变，旧的数字自动作废。
别的目录里的文件只读不写，编译出来的东西全部放在自己的 build/ 里。
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CPU, BENCH, SYS, ISS = ROOT / "cpu", ROOT / "cpu/bench", ROOT / "cpu/sys", ROOT / "iss"
OUT = Path(os.environ.get("PERF_BUILD") or HERE / "build").resolve()  # 想从头再来一遍又不动 build/：PERF_BUILD=别的目录 make …
sys.path.insert(0, str(ROOT / "tools"))
from env import riscv_prefix, tool_env  # noqa: E402


def load(path: str, name: str):
    """别的目录里的脚本，按路径当模块装进来。不把那个目录放进 sys.path：cpu/sys 里有一个 numbers.py，会顶掉标准库里同名的模块。"""
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


bench = load("cpu/bench/build.py", "perf_bench")           # 程序清单和编译选项
flow = load("cpu/sys/flow.py", "perf_flow")                # 编译 core_sys 的仿真器

JOBS = int(os.environ.get("JOBS") or 2)
SYS_RTL = SYS / "rtl"
flow.BUILD = OUT / "sys"                                   # core_sys 的仿真器也编译到自己的目录里
LOCK, BUILDING = threading.Lock(), threading.RLock()

# ───────────────────────── 六颗核 ─────────────────────────
# 名字：（中文名，目录，顶层模块，指令集，和存储器打交道的方式）
CORES = {
    "single": ("单周期", "single", "core_single", "rv32i", "fixed"),
    "multi": ("多周期", "multi", "core_multi", "rv32i", "wait"),
    "pipe": ("五级流水", "pipe", "core_pipe", "rv32i", "fixed"),
    "trap": ("五级流水 + trap", "trap", "core_trap", "rv32i", "fixed"),
    "sys": ("顺序核，带 cache", "sys", "core_sys", "rv32imac", "cache"),
    "dual": ("双发射", "dual", "core_dual", "rv32im", "miss"),
    "ooo": ("乱序", "ooo", "core_ooo", "rv32im", "miss"),
}
SMALL, WIDE = ("single", "multi", "pipe", "trap"), ("dual", "ooo")
PROGRAMS = "coremark dhrystone sort matmul fib list interp crc copy divide".split()


def zh(core: str) -> str:
    return CORES[core][0]


def sh(cmd: list[str], cwd: Path = HERE, ok: tuple = (0,), exe: Path | None = None) -> str:
    p = subprocess.run(cmd, executable=exe, cwd=cwd, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if p.returncode not in ok:
        sys.exit(f"{' '.join(cmd)[:240]}\n{p.stdout[-2500:]}")
    return p.stdout


def digest(*parts) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.read_bytes() if isinstance(p, Path) else str(p).encode())
        h.update(b"\0")
    return h.hexdigest()[:24]


class Store:
    """build/perf.json：钥匙 → 结果"""
    def __init__(self):
        self.path = OUT / "perf.json"
        self.d = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def get(self, key: str, make):
        if key not in self.d:
            res = make()
            with LOCK:
                now = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}     # 可能有别的进程也在写
                self.d = {**now, **self.d, key: res}
                OUT.mkdir(exist_ok=True)
                tmp = self.path.with_suffix(f".{os.getpid()}.tmp")
                tmp.write_text(json.dumps(self.d, ensure_ascii=False), encoding="utf-8")
                tmp.replace(self.path)
        return self.d[key]


STORE = Store()


def each(f, items: list) -> list:
    """同时跑几个（默认 2 个，JOBS= 可以改），次序不变。"""
    with ThreadPoolExecutor(JOBS) as pool:
        return list(pool.map(f, items))


def makefile_rtl(folder: str) -> list[Path]:
    """一颗核由哪些文件组成，听它自己的 Makefile 的。"""
    text = (CPU / folder / "Makefile").read_text(encoding="utf-8")
    names = re.search(r"^RTL\s*=\s*((?:.*\\\n)*.*)$", text, re.M).group(1).replace("\\\n", " ")
    return [(CPU / folder / f).resolve() for f in names.replace("$(COMMON)", "../common").replace("$(DUAL_D)", "../dual").split()]


# ───────────────────────── 程序 ─────────────────────────
def elf(name: str, isa: str, runtime: str = "bench", flags: str = "", sources: list[str] | None = None, tag: str = "", opt: str = "-O2", own: list[str] | None = None) -> Path:
    """编译一个程序。sources 不写就是 cpu/bench 里的那一个；路径从 cpu/bench 看过去。
    runtime = small：给没有 CSR 的小核用的运行环境。own：顶替 cpu/bench 里给这个程序登记的选项。"""
    if sources is None:
        sources, listed, _ = {**bench.PROGRAMS, **bench.LONG}[name]
        own = listed if own is None else own
    own = own or []
    small = runtime == "small"
    out = OUT / "elf" / ("-".join(filter(None, [isa, runtime if small else "", tag])) or "plain") / f"{name}.elf"
    shown = f"{opt} {flags}".strip() + f" -march={isa} -mabi=ilp32"
    prefix = riscv_prefix() or sys.exit("没有找到 RISC-V 编译器；运行 python3 tools/setup.py --riscv 安装")
    gcc = [prefix + "gcc", f"-march={bench.march(isa)}", *(["-I../perf/runtime"] if small else []), *bench.COMMON, opt, *flags.split()]
    crt = "../perf/runtime/crt0.S" if small else "runtime/crt0.S"
    steps, objs = [], []
    for src in [crt, "runtime/rt.c", *sources]:
        obj = out.with_name(f"{name}-{Path(src).stem}.o")
        mine = ["-std=gnu17"] if src in (crt, "runtime/rt.c") else [f'-DCOMPILER_FLAGS="{shown}"', *own]
        steps.append([*gcc, *mine, "-c", src, "-o", str(obj)])
        objs.append(str(obj))
    steps.append([*gcc, *bench.LINK, *objs, "-o", str(out), "-lc", "-lgcc"])
    files = [BENCH / s for s in [crt, "runtime/rt.c", "runtime/rt.h", "runtime/link.ld", *sources]] + sorted((BENCH / sources[0]).parent.glob("**/*.h")) + sorted((HERE / "runtime").glob("*"))
    key = digest(steps, *files)
    stamp = out.with_suffix(".stamp")
    with BUILDING:
        if not (out.exists() and stamp.exists() and stamp.read_text() == key):
            out.parent.mkdir(parents=True, exist_ok=True)
            for cmd in steps:
                sh(cmd, BENCH)
            stamp.write_text(key)
    return out


def program_for(core: str, name: str) -> Path:
    """比赛用的程序：同一份 C 源码，按每颗核支持的指令集编译。
    四颗小核用同一个文件；两颗宽的核，函数入口对齐到取指块（理由见双发射那一章）。"""
    isa = CORES[core][3]
    if core in SMALL:
        return elf(name, isa, "small")
    return elf(name, isa, tag="align8", flags="-falign-functions=8") if core in WIDE else elf(name, isa)


# ───────────────────────── 仿真器 ─────────────────────────
def built(out: Path, key: str, make) -> Path:
    """out 目录里的 sim：钥匙没有变就不重新编译。"""
    stamp, sim = out / "stamp", out / "sim"
    with BUILDING:
        if not (sim.exists() and stamp.exists() and stamp.read_text() == key):
            out.mkdir(parents=True, exist_ok=True)
            stamp.unlink(missing_ok=True)
            make()
            stamp.write_text(key)
    return sim


def libiss() -> Path:
    lib = ISS / "build/libiss.a"
    with BUILDING:                                         # 几个线程同时第一次用到它，只许编译一遍
        if not lib.exists():
            sh(["make", "-s", "-C", str(ISS), "all"])
    return lib


def small_sim(core: str, swap: dict[str, Path] | None = None, name: str = "") -> Path:
    """四颗小核。swap：{文件名: 顶替它的文件}，练习用。"""
    folder, top = CORES[core][1:3]
    rtl = [(swap or {}).get(f.name, f) for f in makefile_rtl(folder)]
    out = OUT / f"v_{name or core}"
    defs = [f"-DCORE={top}", "-DPLATFORM"] + (["-DONE_PORT"] if core == "multi" else []) + (["-DTRAPS", "-DCORE_PARAMS=,.EBREAK_HALTS(0)"] if core == "trap" else [])
    main, machine = HERE / "tb/sim_small.cpp", CPU / "tb/machine.sv"
    cmd = ["verilator", "--cc", "--exe", "--build", "-O3", "--x-assign", "fast", "--x-initial", "fast", "--noassert", "-Wno-lint", "-Wno-style", "-Wno-TIMESCALEMOD",
           *defs, "--top-module", "machine", "-Mdir", str(out), "-o", "sim", *map(str, rtl), str(machine), str(main), str(libiss()), "-CFLAGS", f"-std=c++17 -O2 -I{ISS}"]
    return built(out, digest(cmd[:-6], *rtl, main, machine, libiss()), lambda: sh(cmd))


def wide_sim(core: str, params: str = "") -> Path:
    """双发射和乱序：用它们自己的 Makefile 编译，产物放到自己这里。"""
    folder, top = CORES[core][1:3]
    given = dict(p.split("=") for p in params.split())
    tag = "".join(f"_{k}{v}" for k, v in given.items())
    base = OUT / f"w_{core}{tag}"
    order = {"dual": ("DUAL", "IQ_DEPTH", "BTB_ENTRIES"), "ooo": ("WIDTH", "ROB", "RS", "LSQ", "IQ_DEPTH", "BTB_ENTRIES")}[core]
    exe = base / f"v_{top}{''.join(f'_{k}{given[k]}' for k in order if k in given)}_platform/sim"
    files = makefile_rtl(folder) + sorted((CPU / folder / "tb").glob("*.[sc]*")) + [CPU / "dual/tb/sim_main.cpp", libiss()]

    def make():
        base.mkdir(parents=True, exist_ok=True)
        sh(["make", "-s", "-C", str(CPU / folder), str(exe), f"B={base}", "MAP=platform", *params.split()])
        (base / "sim").unlink(missing_ok=True)
        (base / "sim").symlink_to(exe)
    return built(base, digest(params, *files), make)


SWAPS: dict[str, dict[str, Path]] = {}                     # core_sys 的变体：名字 → {文件名: 顶替它的文件}；“+” 开头的是多出来的文件


def variant(name: str, edits: list[tuple[str, str, str]], extra: list[Path] = ()) -> str:
    """登记 core_sys 的一个变体。edits 是 (文件名, 原文, 换成)：在 cpu/sys/rtl 的副本上改，原件不动。"""
    folder, texts = OUT / "variants" / name, {}
    for file, old, new in edits:
        texts.setdefault(file, (SYS_RTL / file).read_text(encoding="utf-8"))
        if texts[file].count(old) != 1:
            sys.exit(f"变体 {name}：cpu/sys/rtl/{file} 改过了，下面这段找不到，或者不止一处\n{old}")
        texts[file] = texts[file].replace(old, new)
    folder.mkdir(parents=True, exist_ok=True)
    for file, text in texts.items():
        if not (folder / file).exists() or (folder / file).read_text(encoding="utf-8") != text:
            (folder / file).write_text(text, encoding="utf-8")
    SWAPS[name] = {f: folder / f for f in texts} | {f"+{p.name}": p for p in extra}
    return name


def hpm() -> str:
    """把 rtl/hpm.sv 接进 core_sys：csr.sv 加一个输入口和一个例化，core_sys.sv 把性能事件接过来。"""
    return variant("hpm", [
        ("csr.sv", "    input  logic        retire,  ", "    input  sys_pkg::perf_t ev,                  // 性能事件，交给 hpm.sv\n    input  logic        retire,  "),
        ("csr.sv", "    logic [63:0] mcycle, minstret;\n", "    logic [63:0] mcycle, minstret;\n    logic [31:0] hpm_rdata;\n"),
        ("csr.sv", "            default: known = (num[11:5]", "            default: begin rdata = hpm_rdata; known = (num[11:5]"),
        ("csr.sv", "                             && num[4:0] >= 5'd3;\n", "                             && num[4:0] >= 5'd3; end\n"),
        ("csr.sv", "    // 计数器。写 minstret", "    hpm u_hpm (.clk, .rst, .ev, .num, .we, .wdata, .rdata (hpm_rdata));\n\n    // 计数器。写 minstret"),
        ("core_sys.sv", ".retire (commit && !m.dbg),\n", ".retire (commit && !m.dbg), .ev (perf),\n"),
    ], [HERE / "rtl/hpm.sv"])


_stock = flow.rtl_files
flow.rtl_files = lambda bug="", text="full": [str(SWAPS.get(bug, {}).get(Path(f).name, f)) for f in _stock("", text)] + [str(p) for n, p in SWAPS.get(bug, {}).items() if n.startswith("+")]


def sys_sim(config: str = "full", variant: str = "") -> Path:
    """core_sys。variant 是 SWAPS 里登记过的变体；hpm 那一种还要换一份认得计数器的模拟器。"""
    with BUILDING:
        libiss()
        flow.ISS = iss_with_counters() if variant.startswith("hpm") else ISS
        return flow.build(config, fast=True, bug=variant)


def iss_with_counters() -> Path:
    """逐条对照时，mcycle 读出什么以处理器为准，因为模拟器没有“周期”。mhpmcounter 也是数周期的，道理一样，
    可是课程的模拟器把它们当成恒为 0。这里拿它的源文件改一行，单独编译一份。"""
    out = OUT / "iss"
    text = (ISS / "hart.cpp").read_text(encoding="utf-8")
    old = "if (n == CSR_MCYCLE || n == CSR_CYCLE || n == CSR_TIME) old = dut->rd_data;"
    if old not in text:
        sys.exit("iss/hart.cpp 改过了，gauge.py 里要替换的那一行已经找不到")
    text = text.replace(old, old.replace("n == CSR_TIME)", "n == CSR_TIME || (n >= 0xb03 && n <= 0xb1f)       // 性能计数器：同样以处理器为准\n                || (n >= 0x323 && n <= 0x33f))"))
    files = [p for p in sorted(ISS.glob("*.cpp")) + sorted(ISS.glob("*.h")) if p.name != "main.cpp"]
    key, stamp = digest(text, *files), out / "stamp"
    if not (stamp.exists() and stamp.read_text() == key):
        (out / "build").mkdir(parents=True, exist_ok=True)
        for f in files:
            (out / f.name).write_text(text if f.name == "hart.cpp" else f.read_text(encoding="utf-8"), encoding="utf-8")
        objs = []
        for f in files:
            if f.suffix == ".cpp":
                objs.append(f"build/{f.stem}.o")
                sh(["c++", "-std=c++17", "-O2", "-I.", "-c", f.name, "-o", objs[-1]], out)
        (out / "build/libiss.a").unlink(missing_ok=True)
        sh(["ar", "rcs", "build/libiss.a", *objs], out)
        stamp.write_text(key)
    return out


# ───────────────────────── 运行 ─────────────────────────
def last_json(out: str) -> dict:
    return json.loads(next(t for t in out.splitlines() if t.startswith("{")))


def go(core: str, prog: Path, wait: int = 0, sim: Path | None = None, params: str = "", fresh: bool = False) -> dict:
    """在一颗小核或宽核上跑一个程序，逐条和模拟器核对。
    wait：多周期的核每次访存多等几个周期；宽的核每次 miss 多等几个周期；别的核不会等。"""
    kind = CORES[core][4]
    if wait and kind == "fixed":
        raise ValueError(f"{core} 不会等存储器")
    sim = sim or (small_sim(core) if core in SMALL else wide_sim(core, params))
    plus = ([f"+lat={wait}"] if kind == "wait" else [f"+miss={wait}"]) if wait else []
    isa = {"trap": "rv32i_zicsr_zicntr"}.get(core, "rv32i") if core in SMALL else "rv32im_zicsr_zicntr"

    def run():
        opts = ["--isa", isa, "--json", "--max", "2000000000", *(["--multi"] if core == "multi" else []), *plus, str(prog)]
        # 仿真器把 ELF 先换成一份 hex，写在 argv[0] 所在的目录里。同一个程序同时跑两份，这个文件就会互相踩：给每次运行一个自己的目录
        OUT.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=OUT, prefix="run_") as tmp:
            return last_json(sh([f"{tmp}/sim", *opts], exe=sim))
    key = "go " + digest(core, params, plus, (sim.parent / "stamp"), prog)
    r = run() if fresh else STORE.get(key, run)
    return {**r, "cpi": r["cycles"] / r["insns"]}


def go_sys(prog: Path, lat: int, config: str = "full", variant: str = "", extra: tuple = (), fresh: bool = False) -> dict:
    """在 core_sys 上跑，两个总线口的 latency 都是 lat。返回 cycles、insns 和它的全部计数器；程序打印的文字在 text 里。"""
    sim = sys_sim(config, variant)

    def run():
        # 结果文件放在这次运行自己的目录里：同一件事可能有两个线程同时在做
        with tempfile.TemporaryDirectory(dir=OUT, prefix="run_") as tmp:
            js = Path(tmp) / "counts.json"
            text = sh([str(sim), "--ram", "1M", "--lat", str(lat), "--json", str(js), *extra, str(prog)])
            r = json.loads(js.read_text(encoding="utf-8"))
        return {**r, "insns": r["instructions"], "text": text.split("\nPASS")[0] if not text.startswith("PASS") else ""}
    key = "sys " + digest((sim.parent / "stamp"), prog, lat, extra)
    r = run() if fresh else STORE.get(key, run)
    return {**r, "cpi": r["cycles"] / r["insns"]}


# ───────────────────────── 排版 ─────────────────────────
def width(s: str) -> int:
    return sum(2 if ord(ch) > 0x2e80 else 1 for ch in s)


def grid(rows: list[list[str]], left: int = 1) -> None:
    """第一行是表头。前 left 列左对齐，其余右对齐。"""
    w = [max(width(r[k]) for r in rows) for k in range(len(rows[0]))]
    for r in rows:
        print("  ".join(r[k] + " " * (w[k] - width(r[k])) if k < left else " " * (w[k] - width(r[k])) + r[k] for k in range(len(r))).rstrip())

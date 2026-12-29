#!/usr/bin/env python3
"""把 cores.py 里的任意一颗处理器编译成仿真程序并运行；平时通过 Makefile 使用。

    python3 flow.py list                       有哪些处理器
    python3 flow.py sim   名字 [选项] 程序…     运行程序（.hex、.elf、.s，或者 cpu/bench 里的名字，例如 sort）；选项见 tb/sim.cpp
    python3 flow.py tests 名字… [选项]          官方指令测试，41 个程序；加 --jitter 1 就在不规矩的存储器上跑
    python3 flow.py random 名字… [--n 20]       随机程序
"""
from __future__ import annotations

import fcntl
import hashlib
import importlib.util
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "tools")]
from cores import CORES, HEADERS, INCLUDE, SOURCES, Core  # noqa: E402
from env import iss_bin, riscv_prefix, tool_env  # noqa: E402

BUILD = HERE / "build"
ISS = ROOT / "iss"
BENCH = ROOT / "cpu/bench"
JOBS = int(os.environ.get("JOBS") or 4)
RECIPE = 5                                       # 改了编译命令就加 1，让旧的产物作废
# 别人的代码有别人的风格：他们自己的 lint 规矩和我们不同，编译时不提这些
QUIET = ["-Wno-fatal", "-Wno-lint", "-Wno-style", "-Wno-TIMESCALEMOD", "-Wno-MULTIDRIVEN", "-Wno-USEBEFOREDECL"]


def run(cmd: list[str], cwd: Path = HERE) -> subprocess.CompletedProcess:
    return subprocess.run([str(c) for c in cmd], cwd=cwd, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, errors="replace")


def core(name: str) -> Core:
    if name not in CORES:
        sys.exit(f"没有 {name} 这颗核；有：{' '.join(CORES)}")
    c = CORES[name]
    missing = [f for f in SOURCES[c.src] if not f.is_file()]
    if missing:
        sys.exit(f"FAIL  没有找到 {missing[0].name}。先下载这些核：python3 tools/setup_cores.py" if ".tools" in str(missing[0])
                 else f"FAIL  没有找到 {missing[0]}")
    return c


def sources(c: Core, adapter: str = "", patch: tuple[str, str, str] | None = None, into: Path | None = None, mirror: Path | None = None) -> list[Path]:
    """要编译的文件。patch = (文件名, 原文, 改成)：在 into 里放一份改过的拷贝来顶替，下载的那份不动。
    mirror：上游的文件全部拷贝到这里，补丁也打在这里（改坏的那一份不会单独露出来）"""
    files = [*SOURCES[c.src], Path(adapter) if adapter else HERE / f"adapters/{c.adapter}.sv", *[HERE / m for m in c.more]]
    if mirror:
        mirror.mkdir(parents=True, exist_ok=True)
        for i, f in enumerate(files):
            if ".tools" in f.parts:
                files[i] = into = mirror / f.name
                data = f.read_bytes()
                if patch and f.name == patch[0]:
                    data = data.replace(patch[1].encode(), patch[2].encode())
                if not files[i].exists() or files[i].read_bytes() != data:
                    files[i].write_bytes(data)
    elif patch:
        name, old, new = patch
        k = next((i for i, f in enumerate(files) if f.name == name), -1)
        if k < 0:
            sys.exit(f"FAIL  {name} 不在这颗核的源文件里")
        text = files[k].read_text(encoding="utf-8")
        if text.count(old) != 1:
            sys.exit(f"FAIL  {name} 里要替换的原文出现了 {text.count(old)} 次，应当正好 1 次")
        into.mkdir(parents=True, exist_ok=True)
        files[k] = into / name
        files[k].write_text(text.replace(old, new), encoding="utf-8")
    return files


def includes(c: Core) -> list[Path]:
    """头文件在哪些目录里"""
    picked = BUILD / f"headers_{c.src}"
    for f in HEADERS.get(c.src, []):
        picked.mkdir(parents=True, exist_ok=True)
        if not (picked / f.name).exists() or (picked / f.name).read_bytes() != f.read_bytes():
            (picked / f.name).write_bytes(f.read_bytes())
    return [HERE / "adapters", *INCLUDE.get(c.src, []), *([picked] if c.src in HEADERS else [])]


def build(name: str, adapter: str = "", patch: tuple[str, str, str] | None = None, tag: str = "", defs: tuple[str, ...] = (),
          mirror: Path | None = None) -> Path:
    """编译出 build/<名字>/sim，返回它的路径。源文件和参数都没有变，就不重新编译。"""
    c = core(name)
    out = BUILD / (tag or name)
    files = sources(c, adapter, patch, out / "patched", mirror)
    bench, lib = HERE / "tb/sim.cpp", iss_bin().with_name("libiss.a")
    given = [*c.defs, *c.retire, "RETIRE", *defs]
    h = hashlib.sha256(repr((RECIPE, given, sorted(c.params.items()), c.isa, c.late, c.fence_reads, c.cached, c.base, [str(f) for f in files])).encode())
    for f in [*files, HERE / "adapters/ports.svh", bench, lib, ISS / "lockstep.h", ISS / "rv32.h"]:
        h.update(f.read_bytes())
    stamp, sim = out / "stamp", out / "sim"
    out.mkdir(parents=True, exist_ok=True)
    lock = open(out / "lock", "w")                                # 两个 make 同时开着，也只有一个在编译；另一个等它编完
    fcntl.flock(lock, fcntl.LOCK_EX)
    if sim.exists() and stamp.exists() and stamp.read_text() == h.hexdigest():
        return sim
    stamp.unlink(missing_ok=True)
    cmd = ["verilator", "--cc", "--exe", "--build", "-j", str(max(1, JOBS // 2)), "-O3", "--noassert", "--trace-vcd", *QUIET,
           "--x-assign", "unique", "--x-initial", "unique", "--timescale-override", "1ns/1ns", "--top-module", "dut", "-Mdir", out / "obj", "-o", sim,
           *[f"-D{d}" for d in given], *[f"-G{k}={v}" for k, v in c.params.items()],
           *[f"-I{d}" for d in includes(c)], *files, bench, lib,
           "-CFLAGS", f"-std=c++17 -O2 -I{ISS} -DISA=\\\"{c.isa}\\\" -DLATE_WDATA={int(c.late)} -DFENCE_READS={int(c.fence_reads)} -DCACHED={int(c.cached)} -DRAM_BASE={c.base:#x}u", "-MAKEFLAGS", "OPT_FAST=-O2 OPT_SLOW=-O1"]
    p = run(cmd)
    (out / "build.log").write_text(p.stdout, encoding="utf-8")
    if p.returncode or not sim.exists():
        sys.exit(f"FAIL  {tag or name} 编译失败，完整输出在 {(out / 'build.log').relative_to(HERE)}\n" + "\n".join(p.stdout.splitlines()[-30:]))
    stamp.write_text(h.hexdigest())
    return sim


# ───────────────────────── 程序 ─────────────────────────
def bench_module():
    spec = importlib.util.spec_from_file_location("bench_build", BENCH / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def program(name: str, isa: str = "rv32i", base: int = 0) -> Path:
    """cpu/bench 里的 C 程序，换上 runtime/ 里不含 CSR 指令的开头，编译成 build/prog/<指令集>/<名字>.elf"""
    b = bench_module()
    if name not in b.PROGRAMS:
        sys.exit(f"没有 {name} 这个程序；有：{' '.join(b.PROGRAMS)}")
    srcs, own, _ = b.PROGRAMS[name]
    out = BUILD / "prog" / (isa + ("_high" if base else "")) / f"{name}.elf"
    prefix = riscv_prefix() or sys.exit("没有找到 RISC-V 编译器；运行 python3 tools/setup.py --riscv 安装")
    gcc = [prefix + "gcc", f"-march={isa}", f"-I{HERE / 'runtime'}", *b.COMMON]
    link = [f"-T{HERE / 'runtime/link.ld'}" if f.startswith("-T") else f for f in b.LINK] + [f"-Wl,--defsym=RAM_BASE={base:#x}"]
    steps, objs = [], []
    for src in [HERE / "runtime/crt0.S", "runtime/rt.c", *srcs]:
        obj = out.with_name(f"{name}-{Path(src).stem}.o")
        flags = ["-std=gnu17"] if "runtime/" in str(src) else [f'-DCOMPILER_FLAGS="-O2 -march={isa}"', *own]
        steps.append([*gcc, *flags, "-c", src, "-o", obj])
        objs.append(obj)
    steps.append([*gcc, *link, *objs, "-o", out, "-lc", "-lgcc"])
    h = hashlib.sha256(repr([[str(x) for x in s] for s in steps]).encode())
    for f in [*sorted((HERE / "runtime").iterdir()), BENCH / "runtime/rt.c", *[BENCH / s for s in srcs], *sorted((BENCH / srcs[0]).parent.glob("**/*.h"))]:
        h.update(f.read_bytes())
    stamp = out.with_suffix(".stamp")
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out.with_suffix(".lock"), "w") as lock:             # 几颗核同时测，要的是同一个程序：一个去编译，别的等它编完
        fcntl.flock(lock, fcntl.LOCK_EX)
        if out.exists() and stamp.exists() and stamp.read_text() == h.hexdigest():
            return out
        stamp.unlink(missing_ok=True)
        for s in steps:
            p = run(s, BENCH)
            if p.returncode:
                sys.exit(f"FAIL  {name}（{isa}）编译失败：\n{p.stdout}")
        stamp.write_text(h.hexdigest())
    return out


def assemble(path: Path, base: int = 0) -> Path:
    out = BUILD / "asm" / f"{path.stem}{'_high' if base else ''}.hex"
    out.parent.mkdir(parents=True, exist_ok=True)
    p = run([sys.executable, "-B", ROOT / "tools/rvasm.py", path, "--base", hex(base), "-o", out])
    if p.returncode:
        sys.exit(p.stdout)
    return out


def find(arg: str, isa: str, base: int = 0) -> str:
    """命令行里的一个程序：文件直接用，.s 先汇编，别的当作 cpu/bench 里的名字"""
    if arg.endswith(".s"):
        return str(assemble(Path(arg).resolve(), base))
    if arg.endswith((".hex", ".elf")) or arg.startswith("-") or arg.isdigit() or "/" in arg:
        return arg
    return str(program(arg, isa, base)) if arg in bench_module().PROGRAMS else arg


def official(isa: str = "rv32i") -> list[Path]:
    files = sorted((ROOT / "cpu/tests/hex/small/rv32ui").glob("*.hex"))
    return [f for f in files if f.stem != "ma_data"]              # ma_data 要求硬件支持不对齐的访存


def official_tests(name: str, sim: Path, opts: list[str]) -> tuple[bool, str]:
    """官方指令测试。已经查明的不一致（cores.py 里的 known）单独跑：它应该失败，要是忽然通过了，也要报告"""
    c = CORES[name]
    if c.base:                                                    # 官方测试的 hex 是从 0 开始的；这一颗改跑四个 C 程序
        p = run([sim, *lat_of(name, opts), *opts, "--quiet", *[program(x, c.isa, c.base) for x in ("crc", "sort", "list", "copy")]])
        return p.returncode == 0, p.stdout.strip().splitlines()[-1] if p.returncode == 0 else p.stdout
    files = official(c.isa)
    p = run([sim, *lat_of(name, opts), *opts, "--quiet", *[f for f in files if f.stem not in c.known]])
    if p.returncode:
        return False, p.stdout
    text = p.stdout.strip().splitlines()[-1]
    for f in files:
        if f.stem in c.known:
            q = run([sim, *lat_of(name, opts), *opts, "--quiet", f])
            if q.returncode == 0:
                return False, f"{f.stem} 这个测试本来应该不一致（{c.known[f.stem]}），现在却通过了"
            text += f"\n      {'':<13}已知的不一致：{f.stem}（{c.known[f.stem]}）"
    return True, text


def lat_of(name: str, opts: list[str]) -> list[str]:
    return [] if "--lat" in opts or "--jitter" in opts else ["--lat", str(CORES[name].lat)]


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "list":
        for name, c in CORES.items():
            print(f"{name:<13} {c.isa:<7} {c.zh}")
        return 0
    names = []
    while args and args[0] in CORES:
        names.append(args.pop(0))
    if cmd == "sim":
        names = names[:1]
    if not names:
        sys.exit(f"要写明是哪一颗核：{' '.join(CORES)}")
    bad = 0
    if cmd == "tests":
        def one(name: str) -> tuple[str, bool, str]:
            core(name)
            return name, *official_tests(name, build(name), args)
        with ThreadPoolExecutor(JOBS) as pool:
            for name, ok, text in pool.map(one, names):
                print(f"{'ok  ' if ok else 'FAIL'}  {name:<13}{text}", flush=True)
                bad += not ok
        print(f"PASS  {len(names)} 颗核" if not bad else f"FAIL  {bad} 颗核没有通过")
        return 1 if bad else 0
    for name in names:
        c, sim = core(name), build(name)
        if cmd == "build":
            print(sim.relative_to(HERE))
            continue
        if cmd == "sim":
            files = [find(a, c.isa, c.base) for a in args]
        elif cmd == "random":
            n = args[args.index("--n") + 1] if "--n" in args else "20"
            opts = [a for i, a in enumerate(args) if a != "--n" and (i == 0 or args[i - 1] != "--n")]
            out = BUILD / "random"
            p = run([sys.executable, "-B", ROOT / "tools/rvgen.py", "--emit", out, "--count", n, "--len", "300", "--seed", "1", "--map", "small", "--isa", "rv32i"])
            if p.returncode:
                sys.exit(p.stdout)
            files = [*opts, "--quiet", "--any-gp", *sorted(out.glob("*.hex"))[:int(n)]]
        else:
            sys.exit(f"没有 {cmd} 这个命令")
        p = run([sim, *lat_of(name, args), *files])
        if cmd == "sim":
            print(p.stdout, end="")
        else:
            lines = p.stdout.strip().splitlines()
            print(f"{'ok  ' if p.returncode == 0 else 'FAIL'}  {name:<13}" + (lines[-1] if p.returncode == 0 else p.stdout), flush=True)
        bad += p.returncode != 0
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""用 Verilator 把整个系统（rtl/soc.f）和测试台（sim/*.cpp）编译成一个可执行文件，最后一行打印它的路径。

    python3 -B sim/build.py                                  默认参数
    python3 -B sim/build.py -GRAM_BYTES=1048576 -GHAS_PWM=1  改 soc_top 的参数
    python3 -B sim/build.py --trace …                        能写波形的版本（慢一些）
    python3 -B sim/build.py --cpu multi …                    换一颗核：处理器的文件换成 alt/multi.f 里的
    python3 -B sim/build.py --swap 文件 …                    用它顶替清单里同名的那一个（文件名里 __ 后面的不算），可以给几次
    python3 -B sim/build.py --list …                         只列出要编译哪些硬件文件
    python3 -B sim/build.py --verbose …                      把完整的命令打印出来

每一种参数各编译一份，放在 build/sim/ 下面自己的目录里；源文件和参数都没有变，就直接用上次的。
"""
from __future__ import annotations

import fcntl
import hashlib
import re
import subprocess
import sys
from pathlib import Path

SOC = Path(__file__).resolve().parents[1]
ROOT = SOC.parent
sys.path.insert(0, str(ROOT / "tools"))
from env import tool_env  # noqa: E402

RECIPE = 5                     # 下面的编译选项改了，就把它加 1


def listed(path: Path, params: dict[str, str] | None = None) -> list[str]:
    """文件清单里的文件，路径相对课程的根目录。“//@ HAS_X”下面的，只在参数 HAS_X 不是 0 时才要；再来一个“//@”为止"""
    files, wanted = [], True
    for t in path.read_text(encoding="utf-8").splitlines():
        if t.startswith("//@"):
            name = t[3:].strip()
            wanted = not name or params is None or value(params.get(name, "0")) != 0
        elif t.strip() and not t.startswith("//") and wanted:
            files.append(t.strip())
    return files


def sources(cpu: str, swaps: list[str], params: dict[str, str]) -> list[str]:
    files = listed(SOC / "rtl/soc.f", params)
    if cpu:
        files = listed(SOC / f"alt/{cpu}.f") + [f for f in files if not f.startswith("cpu/sys/rtl/")]
    for new in swaps:
        name = Path(new).stem.split("__")[0]
        if name not in [Path(f).stem for f in files]:
            raise SystemExit(f"build.py：清单里没有 {name}.sv，{new} 不知道该顶替谁")
        files = [str((SOC / new).resolve().relative_to(ROOT)) if Path(f).stem == name else f for f in files]
    return files


def fitted(model: Path, params: dict[str, str]) -> bool:
    """sim/*.cpp 的开头写着“// build: HAS_VIDEO”的，只在这个参数不是 0 时才编译"""
    m = re.search(r"^// build: (\w+)", model.read_text(encoding="utf-8")[:2000], re.M)
    return not m or value(params.get(m[1], "0")) != 0


def value(text: str) -> int | str:
    """1、'h20、32'h8000_0000、1'b0、128 * 1024 → 整数；别的（字符串）原样返回"""
    m = re.fullmatch(r"\s*(?:\d*'(?P<base>[hdb]))?(?P<digits>[0-9a-fA-F_]+)\s*(?:\*\s*(?P<times>\d+))?\s*", text)
    if not m:
        return text.strip()
    try:
        return int(m["digits"].replace("_", ""), {"h": 16, "b": 2}.get(m["base"], 10)) * int(m["times"] or 1)
    except ValueError:
        return text.strip()


def defaults() -> dict[str, int | str]:
    """soc_top.sv 开头每个参数的默认值"""
    head = (SOC / "rtl/soc_top.sv").read_text(encoding="utf-8").split(") (", 1)[0]
    return {m[1]: value(m[2]) for m in re.finditer(r"^\s*parameter\b.*?(\w+)\s*=\s*([^,/\n]+)", head, re.M)}


def isa(params: dict[str, str], cpu: str) -> str:
    """处理器有哪些扩展，决定指令集模拟器按哪种指令集来对照"""
    if cpu:
        return "rv32i"
    on = {k: value(params.get(k, "1")) != 0 for k in ("M_EXT", "A_EXT", "C_EXT", "U_MODE")}
    return "rv32i" + "".join(c for c, k in zip("macu", on) if on[k]) + "_zicsr_zifencei_zicntr"


def main() -> int:
    args, cpu = sys.argv[1:], ""
    if "--cpu" in args:
        at = args.index("--cpu")
        cpu, args = args[at + 1], args[:at] + args[at + 2:]
    swaps = []
    while "--swap" in args:
        at = args.index("--swap")
        swaps, args = swaps + [args[at + 1]], args[:at] + args[at + 2:]
    trace, verbose, only_list = "--trace" in args, "--verbose" in args, "--list" in args
    params = {}
    for a in args:
        m = re.fullmatch(r"-G(\w+)=(.+)", a)
        if m:
            params[m[1]] = m[2]
        elif a not in ("--trace", "--verbose", "--list"):
            print(__doc__ if a in ("-h", "--help") else f"build.py：不认识 {a}（--help 看用法）", file=sys.stderr)
            return 2
    known = defaults()
    unknown = [k for k in params if k not in known]
    if unknown:
        print(f"build.py：soc_top 没有这个参数：{'、'.join(unknown)}。有的是：{' '.join(known)}", file=sys.stderr)
        return 2
    params = {k: v for k, v in params.items() if value(v) != known[k]}    # 和默认值一样的不算改动
    tag = "_".join(f"{k}-{re.sub(r'[^0-9A-Za-z.]', '', v.rsplit('/', 1)[-1])}" for k, v in sorted(params.items())) or "default"
    if len(tag) > 90:
        tag = tag[:70] + "_" + hashlib.sha256(tag.encode()).hexdigest()[:8]
    if only_list:
        print("\n".join(str(ROOT / f) for f in sources(cpu, swaps, params)))
        return 0
    tag += "".join("+" + re.sub(r"[^\w.]", "-", s.removesuffix(".sv")) for s in swaps)
    out = SOC / "build/sim" / ((f"{cpu}+" if cpu else "") + tag + ("+trace" if trace else ""))
    out.mkdir(parents=True, exist_ok=True)
    sim, stamp, log = out / "sim", out / "stamp", out / "build.log"

    lib = ROOT / "iss/build/libiss.a"
    with open(out / "lock", "w") as lock:                                 # 两个 make 同时要同一份时，后来的等前一个编译完
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not lib.exists():
            p = subprocess.run(["make", "-s", "-C", str(ROOT / "iss")], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=tool_env())
            if p.returncode:
                print(p.stdout, file=sys.stderr)
                return 1
        bench = [f for f in sorted((SOC / "sim").glob("*.cpp")) if fitted(f, params)] + sorted((SOC / "sim").glob("*.h"))
        custom = value(params.get("CUSTOM", "0")) != 0                    # 有自定义指令：模拟器也要认识它们
        bench += [ROOT / "cpu/sys/tb/custom_model.h"] if custom else []
        h = hashlib.sha256(repr((RECIPE, sorted(params.items()), trace)).encode())
        for f in [ROOT / s for s in sources(cpu, swaps, params)] + bench + [lib, ROOT / "iss/rv32.h", ROOT / "iss/lockstep.h"]:
            h.update(f.name.encode() + f.read_bytes())
        if sim.exists() and stamp.exists() and stamp.read_text() == h.hexdigest():
            print(sim.relative_to(SOC))
            return 0
        stamp.unlink(missing_ok=True)
        cmd = ["verilator", "--cc", "--exe", "--build", "-j", "2", "-O3", "--noassert", "-Wno-fatal", "-Wno-lint", "-Wno-style",
               "--x-assign", "unique", "--x-initial", "unique"]            # 没有复位的寄存器和 RAM 由测试台填随机数
        cmd += ["--trace-vcd", "--trace-structs", "--timescale", "1ns/1ns"] if trace else []   # 波形里一个周期 10 ns
        cmd += ["--top-module", "soc_top"] + [f"-G{k}={v}" for k, v in params.items()] + ["-Mdir", str(out / "obj"), "-o", str(sim)]
        cmd += sources(cpu, swaps, params) + [str(f.relative_to(ROOT)) for f in bench if f.suffix == ".cpp"] + [str(lib)]
        flags = f'-std=c++17 -O2 -I{ROOT / "iss"} -I{SOC / "sim"} -DISA=\\"{isa(params, cpu)}\\"' + (" -DTRACE" if trace else "")
        flags += f' -DCUSTOM -I{ROOT / "cpu/sys/tb"}' if custom else ""
        cmd += ["-CFLAGS", flags, "-MAKEFLAGS", "OPT_FAST=-O2 OPT_SLOW=-O1"]
        print("正在用 Verilator 编译整个系统" + (f"（{' '.join(f'{k}={v}' for k, v in params.items())}）" if params else "") + " …", file=sys.stderr, flush=True)
        if verbose:
            print(" ".join(cmd), file=sys.stderr)
        p = subprocess.run(cmd, cwd=ROOT, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        log.write_text(p.stdout, encoding="utf-8")
        if p.returncode or not sim.exists():
            shown = [t for t in p.stdout.splitlines() if "rror" in t] or p.stdout.splitlines()[-30:]
            print("\n".join(shown[:40]) + f"\n编译失败，完整输出在 {log}", file=sys.stderr)
            return 1
        stamp.write_text(h.hexdigest())
    print(sim.relative_to(SOC))
    return 0


if __name__ == "__main__":
    sys.exit(main())

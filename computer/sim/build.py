#!/usr/bin/env python3
"""用 Verilator 把芯片（rtl/g1_f.f 或 rtl/g1_c.f）和外面的模型（sim/）编译成一个可执行文件，最后一行打印它的路径。

    python3 -B sim/build.py f                    变体 F
    python3 -B sim/build.py c                    变体 C
    python3 -B sim/build.py c -GIC_BYTES=8192    改 g1_chip 的参数
    python3 -B sim/build.py c --trace            能写波形的版本（慢一些）
    python3 -B sim/build.py f --swap 文件        用它顶替清单里同名的那一个（文件名里 __ 后面的不算）
    python3 -B sim/build.py f --back 网表        不用源文件，用从位流读回来的网表（fpga/readback.py）当芯片
    python3 -B sim/build.py f --out 目录         编译到别处去（默认 build/）
    python3 -B sim/build.py f … -- 仿真器的选项  编译好就运行，不打印路径。选项见 sim/main.cpp 开头

源文件和参数都没有变，就直接用上次的。
"""
from __future__ import annotations

import fcntl
import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

COMP = Path(__file__).resolve().parents[1]
ROOT = COMP.parent
sys.path.insert(0, str(ROOT / "tools"))
from env import tool_env  # noqa: E402

RECIPE = 1                     # 下面的编译选项改了，就把它加 1


def listed(kind: str, swaps: list[str]) -> list[str]:
    files = [t.strip() for t in (COMP / f"rtl/g1_{kind}.f").read_text(encoding="utf-8").splitlines() if t.strip() and not t.startswith("//")]
    for new in swaps:
        name = Path(new).stem.split("__")[0]
        if name not in [Path(f).stem.split("__")[0] for f in files]:
            raise SystemExit(f"build.py：清单里没有 {name}.sv，{new} 不知道该顶替谁")
        path = str(Path(new).resolve().relative_to(ROOT))
        files = [path if Path(f).stem.split("__")[0] == name else f for f in files]
    return files


def main() -> int:
    args, run = sys.argv[1:], None
    if "--" in args:
        at = args.index("--")
        args, run = args[:at], args[at + 1:]
    if not args or args[0] not in ("f", "c"):
        print(__doc__)
        return 2
    kind, args = args[0], args[1:]
    swaps, out, back = [], COMP / "build", None
    while "--swap" in args:
        at = args.index("--swap")
        swaps, args = swaps + [args[at + 1]], args[:at] + args[at + 2:]
    if "--out" in args:
        at = args.index("--out")
        out, args = Path(args[at + 1]).resolve(), args[:at] + args[at + 2:]
    if "--back" in args:
        at = args.index("--back")
        back, args = Path(args[at + 1]).resolve(), args[:at] + args[at + 2:]
    trace = "--trace" in args
    params = [a for a in args if a.startswith("-G")]
    odd = [a for a in args if a != "--trace" and not a.startswith("-G")]
    if odd:
        raise SystemExit(f"build.py：不认识 {odd[0]}")

    files = listed(kind, swaps)
    params = [f"-GCHIP={int(kind == 'c')}", *params]
    tag = kind + "".join("_" + re.sub(r"\W", "", p[2:]) for p in params[1:]) + "".join("+" + Path(s).stem for s in swaps) + ("+trace" if trace else "")
    if back:                                   # 小单元、块 RAM、大 RAM 用 Yosys 自带的模型
        yosys = Path(shutil.which("yosys", path=tool_env()["PATH"]) or sys.exit("找不到 yosys")).resolve()
        files, params, tag = [str(back), str(yosys.parents[1] / "share/yosys/ice40/cells_sim.v")], ["-DNO_ICE40_DEFAULT_ASSIGNMENTS"], "back"
    where = out / "sim" / tag
    where.mkdir(parents=True, exist_ok=True)
    sim, stamp, log = where / "g1", where / "stamp", where / "build.log"
    bench = [COMP / "sim/main.cpp", COMP / "sim/memory.h", COMP / "sim/people.h", ROOT / "soc/sim/png.h"]
    # 三块 ROM 的内容在启动时才读进来，但是它们变了也要重新生成：Verilator 会把 $readmemh 的文件名写死
    with open(where / "lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        h = hashlib.sha256(repr((RECIPE, params, trace)).encode())
        for f in [ROOT / s for s in files] + bench:
            h.update(f.name.encode() + f.read_bytes())
        if sim.exists() and stamp.exists() and stamp.read_text() == h.hexdigest():
            return finish(sim, run)
        stamp.unlink(missing_ok=True)
        cmd = ["verilator", "--cc", "--exe", "--build", "-j", "3", "-O3", "--noassert", "-Wno-fatal", "-Wno-lint", "-Wno-style",
               "--x-assign", "fast", "--x-initial", "unique", "--top-module", "g1_chip", *params, "-Mdir", str(where / "obj"), "-o", str(sim)]
        cmd += ["--trace-vcd", "--trace-structs", "--timescale", "1ns/1ns"] if trace else []
        cmd += files + ["computer/sim/main.cpp"]
        cmd += ["-CFLAGS", f"-std=c++17 -O3 -I{ROOT / 'soc/sim'} -DCHIP={int(kind == 'c')}" + (" -DTRACE" if trace else "") + (" -DBACK" if back else ""),
                "-MAKEFLAGS", "OPT_FAST=-O3 OPT_SLOW=-O1 OPT_GLOBAL=-O3"]
        print("正在用 Verilator 编译" + ("从位流读回来的网表" if back else f"变体 {kind.upper()}") + " …", file=sys.stderr, flush=True)
        p = subprocess.run(cmd, cwd=ROOT, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        log.write_text(p.stdout, encoding="utf-8")
        if p.returncode or not sim.exists():
            shown = [t for t in p.stdout.splitlines() if "rror" in t] or p.stdout.splitlines()[-30:]
            print("\n".join(shown[:40]) + f"\n编译失败，完整输出在 {log}", file=sys.stderr)
            return 1
        stamp.write_text(h.hexdigest())
    return finish(sim, run)


def finish(sim: Path, run: list[str] | None) -> int:
    if run is None:
        print(sim)
        return 0
    return subprocess.run([str(sim), *run], cwd=ROOT).returncode         # 三块 ROM 的文件名是从课程根目录写起的


if __name__ == "__main__":
    sys.exit(main())

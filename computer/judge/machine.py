"""把整台机器和另一个 C++ 主程序（裁判、录音）编译在一起。办法和 sim/build.py 一样，清单、替换规则也是它的，只是主程序换了一个。

    from machine import build
    exe = build("f", "judge.cpp", swaps=["ex/ps2/ps2_kbd.sv"], out=Path("build"))       源文件没有变，就直接用上次的
"""
from __future__ import annotations

import fcntl
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMP, ROOT = HERE.parent, HERE.parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(COMP / "sim")]
from build import listed  # noqa: E402
from env import tool_env  # noqa: E402

RECIPE = 1


def verilate(top: str, files: list, cpp: Path, where: Path, params: list[str], cflags: str, watch: list[Path]) -> Path:
    """Verilator 编译 files 里的设计（顶层 top）和一个 C++ 主程序，返回可执行文件。watch：C++ 里 include 的文件，变了也要重来。"""
    where.mkdir(parents=True, exist_ok=True)
    exe, stamp, log = where / "sim", where / "stamp", where / "build.log"
    with open(where / "lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        h = hashlib.sha256(repr((RECIPE, top, params, cflags)).encode())
        for f in [*map(Path, files), cpp, *watch]:
            f = f if f.is_absolute() else ROOT / f
            h.update(f.name.encode() + f.read_bytes())
        if exe.exists() and stamp.exists() and stamp.read_text() == h.hexdigest():
            return exe
        stamp.unlink(missing_ok=True)
        cmd = ["verilator", "--cc", "--exe", "--build", "-j", "3", "-O3", "--noassert", "-Wno-fatal", "-Wno-lint", "-Wno-style", "--x-assign", "fast", "--x-initial", "unique",
               "--top-module", top, *params, "-Mdir", str(where / "obj"), "-o", str(exe), *map(str, files), str(cpp), "-CFLAGS", f"-std=c++17 -O3 -I{ROOT / 'soc/sim'} -I{COMP / 'sim'} {cflags}",
               "-MAKEFLAGS", "OPT_FAST=-O3 OPT_SLOW=-O1 OPT_GLOBAL=-O3"]
        p = subprocess.run(cmd, cwd=ROOT, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        log.write_text(p.stdout, encoding="utf-8")
        if p.returncode or not exe.exists():
            said = [t for t in p.stdout.splitlines() if re.search(r"^%Error|error:", t)] or p.stdout.splitlines()[-20:]
            raise SystemExit("\n".join(t.replace(str(ROOT) + "/", "") for t in said[:12]) + "\nFAIL  编译不过")
        stamp.write_text(h.hexdigest())
    return exe


def build(kind: str, main: str, *, swaps=(), params=(), out: Path = COMP / "build", tag: str = "") -> Path:
    """整台机器：kind 是 f 或 c，main 是 judge/ 里的文件名。swaps：用这些文件顶替清单里同名的（文件名里 __ 后面的不算）。"""
    files = listed(kind, [str(s) for s in swaps])
    params = [f"-GCHIP={int(kind == 'c')}", *params]
    name = Path(main).stem + "_" + kind + "".join("_" + re.sub(r"\W", "", p[2:]) for p in params[1:]) + (f"+{tag}" if tag else "")
    watch = [HERE / "player.h", HERE / "eyes.h", COMP / "sim/main.cpp", COMP / "sim/memory.h", COMP / "sim/people.h", ROOT / "soc/sim/png.h"]
    return verilate("g1_chip", files, HERE / main, out / "judge" / name, params, f"-DCHIP={int(kind == 'c')}", watch)


if __name__ == "__main__":                                          # machine.py f desk.cpp [--out 目录] [--swap 文件 …] [--run 给它的选项 …]
    args, run = sys.argv[1:], None
    if "--run" in args:
        args, run = args[:args.index("--run")], args[args.index("--run") + 1:]
    swaps = [args[i + 1] for i, a in enumerate(args) if a == "--swap"]
    out = Path(args[args.index("--out") + 1]).resolve() if "--out" in args else COMP / "build"
    print("正在准备机器，第一次要编译，十几秒 …", file=sys.stderr, flush=True)
    exe = build(args[0], args[1], swaps=swaps, out=out, tag="+".join(sorted({Path(s).stem for s in swaps})))
    sys.exit(subprocess.run([str(exe), *run], cwd=ROOT).returncode if run is not None else print(exe))

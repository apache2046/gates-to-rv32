"""改过的处理器还对不对：拿 cpu/trap 的整套检查来考它。只用标准库。

    python3 cpu.py quick                 官方指令测试、机器模式测试、示例程序，几分钟
    python3 cpu.py all                   再加随机程序（带中断的也有）和两份形式验证
    python3 cpu.py target 目标 …         cpu/trap 的任意一个 make 目标，例如 rvtests
    python3 cpu.py more | formal         只跑随机程序；只跑形式验证
加 RTL=目录 换一份 RTL（默认 rtl/）；只写了一部分文件时，其余用 cpu/ 里原来的。结果的临时文件在 build/cpu/。
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from env import tool_env  # noqa: E402

CPU = ROOT / "cpu" / "trap"
PARTS = ["alu_pkg", "rv_pkg", "alu", "regfile", "decoder", "lsu", "csr", "core_trap"]
OLD = {**{p: ROOT / "cpu/common" / f"{p}.sv" for p in PARTS[:6]}, "csr": CPU / "csr.sv", "core_trap": CPU / "core_trap.sv"}


BASE = {"rtl2": "rtl", "rtl_tool": "rtl2"}                      # rtl2 只写了和 rtl 不同的文件；rtl_tool 是给工具的那一份，只比 rtl2 多一个 ALU


def files(folder: Path, gate: bool = True) -> list[Path]:
    """整颗核的源文件，按编译的先后。folder 里有的用它的，没有的往下找，最后用课程原来的。"""
    where = [folder]
    while where[-1].name in BASE:
        where.append(where[-1].parent / BASE[where[-1].name])
    out = [next((d / f"{p}.sv" for d in where if (d / f"{p}.sv").exists()), OLD[p]) for p in PARTS]
    more = list({p.name: p for d in reversed(where) for p in sorted(d.glob("*.sv")) if p.stem not in PARTS and p.stem not in ("rv32_top", "soc_top")}.values())
    if any("icg" in p.read_text(encoding="utf-8") for p in [*out, *more]) and gate:
        more.insert(0, ROOT / "asic/rtl/icg.sv")
    return out[:2] + more + out[2:]


def make(folder: Path, *what: str, **kv) -> tuple[int, str]:
    rtl = " ".join(os.path.relpath(f, CPU) for f in files(folder))
    b = HERE / "build" / "cpu" / folder.name
    b.mkdir(parents=True, exist_ok=True)
    cmd = ["make", "-s", "-C", str(CPU), *what, f"RTL={rtl}", f"B={os.path.relpath(b, CPU)}", *(f"{k}={v}" for k, v in kv.items())]
    r = subprocess.run(cmd, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    return r.returncode, r.stdout


QUICK = [(["lint"], {}), (["rvtests"], {}), (["mi"], {}), (["cosim-all"], {}), (["results"], {})]
MORE = [(["random"], {"N": 40}), (["random-irq"], {"N": 40}), (["vsim-rvtests"], {}), (["vsim-random"], {"N": 300}), (["vsim-irq"], {"N": 300}), (["vsim-wide"], {})]
# 两份形式验证环境都在 cpu/ 里，直接调用它的 fv.py，结果放自己的目录：名字、环境、几个周期、求解器、另加的宏
FORMAL = [("fv", ROOT / "cpu/tb/fv_core.sv", 10, "abc bmc3", ""), ("fv_alive", ROOT / "cpu/tb/fv_core.sv", 10, "abc bmc3", "-DMAXGAP=4"),
          ("fv_irq", CPU / "fv_trap.sv", 14, "smtbmc bitwuzla", "")]


def formal(folder: Path, name: str, env: Path, depth: int, engine: str, more: str) -> tuple[int, str]:
    b = HERE / "build" / "cpu" / f"{folder.name}_{name}"
    b.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-B", str(ROOT / "cpu/tb/fv.py"), "--env", str(env), "--files", " ".join(map(str, files(folder, False))), "--defs", f"-DCORE=core_trap -DTRAPS -DNO_GATE {more}",
           "--mode", "bmc", "--depth", str(depth), "--engine", engine, "--name", f"{folder.name}_{name}"]
    r = subprocess.run(cmd, cwd=b, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    return r.returncode, r.stdout


def show(what: list[str], rc: int, text: str, full: bool = False) -> None:
    keep = [t for t in text.splitlines() if re.search(r"PASS|FAIL|通过|rror|Warning|%|assert", t)]
    tail = keep[-1] if keep and not rc else "\n        ".join((keep or text.splitlines())[-12:])
    print(f"{'ok  ' if rc == 0 else 'FAIL'}  {' '.join(what):<16}{tail}", flush=True)


def main(a: list[str]) -> int:
    folder = next((Path(x[4:]).resolve() for x in a if x.startswith("RTL=")), HERE / "rtl")
    a = [x for x in a if not x.startswith("RTL=")]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if a[0] == "target":
        kv = dict(x.split("=", 1) for x in a[1:] if "=" in x)
        rc, text = make(folder, *(x for x in a[1:] if "=" not in x), **kv)
        print(text.rstrip())
        return rc
    bad = 0
    for what, kv in {"quick": QUICK, "all": QUICK + MORE, "more": MORE, "formal": []}[a[0]]:
        rc, text = make(folder, *what, **kv)
        show(what, rc, text)
        bad += rc != 0
    for x in FORMAL if a[0] in ("all", "formal") else []:
        rc, text = formal(folder, *x)
        show([x[0]], rc, text)
        bad += rc != 0
    print(f"FAIL  {bad} 项没有通过" if bad else "PASS  全部通过")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

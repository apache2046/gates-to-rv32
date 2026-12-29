#!/usr/bin/env python3
"""全书回归：把每个实验目录的 make check 跑一遍，最后打印一张表。

    python3 tools/check_all.py                 全部目录
    python3 tools/check_all.py labs            只跑 labs/ 下面的
    python3 tools/check_all.py cpu/single soc  只跑点名的目录
    python3 tools/check_all.py --quick         跳过标了“慢”的目录（见下面的 SLOW）
    python3 tools/check_all.py --list          只列出会跑哪些
    python3 tools/check_all.py -j 4            同时跑几个目录（默认 4）
    python3 tools/check_all.py --bare          只给系统自带的 PATH（作者用：确认没有依赖本机另外装的工具）
    python3 tools/check_all.py --clean         删掉每个目录的 build/

一个目录算通过：make check 的退出码是 0，并且输出里真的有 PASS。每个目录的完整输出在 build/check/<目录>.log。
需要的工具没有装的目录会标成“跳过”，不算失败，但最后会列出来。
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import ROOT, bare_env, tool_env  # noqa: E402

BARE = False

LOGS = ROOT / "build" / "check"
TOPS = ("tools/tests", "labs", "iss", "cpu", "soc", "fpga", "asic", "pcb", "computer")
SLOW = ("cpu/sys", "cpu/ooo", "soc/linux", "asic/gds", "asic/tiny", "asic/chip", "fpga", "pcb/flow", "pcb/g1", "computer")          # --quick 时跳过
GCC, SETUP = "xpack-riscv-none-elf-gcc*", "python3 tools/setup.py --"
NEED = [                                    # 要先装什么：.tools/ 下的路径，setup.py 的参数，哪些目录用得到。缺了就跳过
    ("pdk/sky130_spice", "spice", "asic/spice asic/pdn"),
    ("pdk/sky130_spice/analog_tt.spice", "spice", "asic/analog"),
    ("opensta/bin/sta", "sta", "asic/sta asic/power"),
    ("opensta/bin/sta|librelane/venv/bin/sta", "sta", "asic/hand/gate asic/hand/lib"),          # 两个里有一个就行
    ("librelane/venv", "gds", "asic/gds asic/tiny"),
    ("librelane/openvaf", "chip", "asic/chip"),
    ("uvm", "uvm", "labs/uvm"),
    ("cores", "cores", "cpu/others"),
    (GCC, "riscv", "labs/iss labs/cache1 labs/cache2 labs/mext labs/cext labs/bpred cpu/bench cpu/ooo cpu/perf cpu/sys cpu/others soc fpga/soc fpga/board fpga/la pcb/g1 computer"),
    ("pdk/sky130_fd_sc_hd", "pdk", "=asic asic/dft asic/sta asic/power asic/spice asic/analog asic/pdn asic/gds asic/tiny asic/cellib asic/hand"),
]


def targets() -> list[str]:
    """有 Makefile 并且里面有 check 目标（自己写的，或者来自 common.mk / cpu.mk）的目录。"""
    out = []
    for top in TOPS:
        for mk in sorted((ROOT / top).rglob("Makefile")) if (ROOT / top).is_dir() else []:
            rel = mk.parent.relative_to(ROOT)
            if any(p in ("build", "obj_dir", "sim_build", "third_party", "riscv-tests") or p.startswith(".") for p in rel.parts):
                continue
            text = mk.read_text(encoding="utf-8")
            if re.search(r"^check\b.*:", text, re.M) or re.search(r"^include\s+\S*(common|cpu)\.mk", text, re.M):
                out.append(str(rel))
    return out


def missing_tool(d: str) -> str:
    for pat, option, dirs in NEED:
        if any(d == x.lstrip("=") or (x[0] != "=" and d.startswith(x + "/")) for x in dirs.split()) and not any(list((ROOT / ".tools").glob(p)) for p in pat.split("|")):
            return SETUP + option
    return ""


def one(d: str) -> tuple[str, str, float, str]:
    how = missing_tool(d)
    if how:
        return d, "跳过", 0.0, f"先运行 {how}"
    log = LOGS / (d.replace("/", "_") + ".log")
    t0 = time.time()
    with open(log, "wb") as f:
        rc = subprocess.run(["make", "check"], cwd=ROOT / d, env=bare_env() if BARE else tool_env(), stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT).returncode
    text = log.read_text(encoding="utf-8", errors="replace")
    secs = time.time() - t0
    if rc == 0 and "PASS" in text:
        return d, "PASS", secs, ""
    last = [t for t in text.rstrip().split("\n") if t.strip()][-6:]
    return d, "FAIL", secs, ("退出码 0，但输出里没有 PASS\n" if rc == 0 else "") + "\n".join("        " + t[:160] for t in last)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dirs", nargs="*")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--clean", action="store_true")
    ap.add_argument("--bare", action="store_true")
    ap.add_argument("-j", type=int, default=4)
    a = ap.parse_args()
    global BARE
    BARE = a.bare
    todo = targets()
    if a.dirs:
        want = [d.rstrip("/") for d in a.dirs]
        todo = [t for t in todo if any(t == w or t.startswith(w + "/") for w in want)]
        if not todo:
            sys.exit(f"这些目录里没有 make check：{' '.join(want)}")
    if a.quick:
        todo = [t for t in todo if not any(t == s or t.startswith(s + "/") for s in SLOW)]
    if a.list:
        print("\n".join(todo))
        return 0
    if a.clean:
        for t in todo:
            for b in ("build", "obj_dir", "sim_build"):
                shutil.rmtree(ROOT / t / b, ignore_errors=True)
        print(f"清理了 {len(todo)} 个目录")
        return 0
    LOGS.mkdir(parents=True, exist_ok=True)
    t0, res = time.time(), []
    # 好几个目录都要用指令集模拟器的库：先编译好，免得同时开工的几个目录抢着编译同一份
    subprocess.run(["make", "-s", "-C", str(ROOT / "iss"), "all"], env=bare_env() if BARE else tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with ThreadPoolExecutor(max_workers=max(1, a.j)) as pool:
        for d, st, secs, why in pool.map(one, todo):
            res.append((d, st))
            print(f"{st:<4}  {d:<24} {secs:6.0f} s" + (f"\n{why}" if st == "FAIL" else f"   {why}" if why else ""), flush=True)
    bad, skip = [d for d, s in res if s == "FAIL"], [d for d, s in res if s == "跳过"]
    print(f"\n{'FAIL' if bad else 'PASS'}：{len(res) - len(bad) - len(skip)} 个目录通过，{len(bad)} 个失败，{len(skip)} 个跳过，用时 {(time.time() - t0) / 60:.1f} 分钟"
          + (f"\n失败的：{' '.join(bad)}（日志在 build/check/）" if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

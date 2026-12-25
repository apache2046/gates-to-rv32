#!/usr/bin/env python3
"""编译设计，再用 Python 写的测试去测它。cocotb 装在工具合集自带的 Python 里，所以要用那个 Python 运行：

    tabbypy3 -B run.py test_fifo                                       被测电路默认是 ../oop/fifo.sv，仿真器默认 Icarus
    tabbypy3 -B run.py test_fifo --sim verilator --test corner_test    换仿真器，只跑一个测试
    tabbypy3 -B run.py test_fifo --dut fifo_lap --seed 3 --set N=5000  --dut 可以只写名字，会到各章的 bugs/ 里去找
    tabbypy3 -B run.py test_fifo --param DEPTH=16                      模块参数；不写就用设计里的默认值
    tabbypy3 -B run.py hello --log                                     把 cocotb 自己的日志也全部打印出来
    tabbypy3 -B run.py hello --wave                                    记录波形，放在 build/hello.vcd

测试写在 steps/、bench/ 里，文件名就是模块名。最后一行是 PASS 或 FAIL，退出码相应为 0 或 1。
"""
from __future__ import annotations

import argparse
import logging
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUITE = Path(sys.executable).resolve().parents[1]                # 工具合集的根目录

try:
    from cocotb_tools.runner import get_runner
except ImportError:
    sys.exit("这个 Python 里没有 cocotb：请用 tabbypy3 -B run.py …（或者直接 make）")

# 合集里的 Python 会把自己的环境变量传给子进程，电脑上别的 python3 因此启动不了，Verilator 的编译就会失败。
# 把合集自己的 python3 放到最前面就好了
os.environ["PATH"] = f"{SUITE}/py3bin{os.pathsep}{SUITE}/bin{os.pathsep}" + os.environ["PATH"]
for sub in ("steps", "bench", "."):
    sys.path.insert(0, str(HERE / sub))                          # runner 会把这份搜索路径交给仿真里的 Python
sys.path.append(str(HERE.parents[1] / ".tools" / "cocotbext"))   # 现成的总线模型，python3 tools/setup.py --cocotb 装的


def build(dut: Path, top: str, sim: str, params: dict | None = None, waves: bool = False) -> tuple[Path, float]:
    """编译，返回（放结果的目录，用了几秒）。每次都从头编译：上次失败留下的半成品会让这一次莫名其妙地失败。"""
    d = HERE / "build" / f"{sim}_{dut.stem}"
    d.mkdir(parents=True, exist_ok=True)
    t = time.time()
    try:
        get_runner(sim).build(sources=[dut], hdl_toplevel=top, build_dir=d, always=True, clean=True, waves=waves, parameters=params or {}, timescale=("1ns", "1ps"),
                              build_args=["-Wno-fatal"] if sim == "verilator" else [], log_file=d.parent / f"{d.name}.build.log")
    except (subprocess.CalledProcessError, SystemExit):
        print((d.parent / f"{d.name}.build.log").read_text(encoding="utf-8", errors="replace")[-2000:])
        sys.exit(f"FAIL  编译不过：{dut}")
    return d, time.time() - t


def test(d: Path, module: str, top: str, sim: str, tests: list[str] | None = None, seed: int = 1, env: dict[str, str] | None = None, waves: bool = False) -> dict[str, tuple[bool, str]]:
    """运行，返回 {测试名: (通过了没有, 没通过时的说明)}。日志留在 d/run.log。"""
    xml = d / "results.xml"
    xml.unlink(missing_ok=True)
    extra = {"COCOTB_ANSI_OUTPUT": "0", "PYTHONDONTWRITEBYTECODE": "1", **(env or {})}      # 后一个：不要在源码旁边留下 __pycache__
    if sys.platform == "darwin":
        extra["DYLD_FALLBACK_LIBRARY_PATH"] = f"{SUITE}/lib"     # 没有它，Verilator 编出来的程序找不到 Python，而且只说一句“没有测试”就正常退出
    runner = get_runner(sim)
    runner.log.setLevel(logging.CRITICAL)                        # 仿真器在退出时崩溃（见 quiet_end）不影响结论，不必吓人
    try:
        runner.test(hdl_toplevel=top, hdl_toplevel_lang="verilog", test_module=module, build_dir=d, test_dir=d, testcase=tests or None, seed=seed, waves=waves,
                    extra_env=extra, results_xml=str(xml), log_file=d / "run.log")
    except (SystemExit, subprocess.CalledProcessError):
        pass                                                     # 对错由 results.xml 说了算
    out: dict[str, tuple[bool, str]] = {}
    if xml.exists():
        for case in ET.parse(xml).getroot().iter("testcase"):
            if case.find("skipped") is not None:                 # 没有选中的测试也会列出来
                continue
            bad = next((c for c in case if c.tag in ("failure", "error")), None)
            why = "" if bad is None else (bad.get("error_msg") or bad.get("message") or bad.text or "").strip().split("\n")[0]
            out[case.get("name")] = (bad is None, why)
    return out


def find_dut(name: str) -> Path:
    """名字或路径 → 文件"""
    for p in (HERE / name, *(HERE.parent / ch / sub / f"{name}.sv" for ch in ("oop", "uvm", "cocotb") for sub in ("bugs", "."))):
        if p.is_file():
            return p.resolve()
    sys.exit(f"找不到被测电路 {name}")


LOGLINE = re.compile(r"^\s*(?:-\.--|[\d.]+)[a-z]{1,2} +(?:TRACE|DEBUG|INFO|WARNING|ERROR|CRITICAL) ")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("module")
    ap.add_argument("--dut", default="../oop/fifo.sv")
    ap.add_argument("--top", default="")
    ap.add_argument("--sim", default="icarus", choices=["icarus", "verilator"])
    ap.add_argument("--test", action="append")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--set", action="append", default=[], metavar="名字=值", help="放进环境变量，测试里用 os.environ 取")
    ap.add_argument("--param", action="append", default=[], metavar="名字=值", help="被测模块的参数")
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--wave", action="store_true")
    a = ap.parse_args()
    dut = find_dut(a.dut)
    top = a.top or dut.stem.split("_")[0]                        # fifo_lap.sv 里的模块还是叫 fifo
    d, _ = build(dut, top, a.sim, {k: int(v) for k, v in (x.split("=", 1) for x in a.param)}, a.wave)
    res = test(d, a.module, top, a.sim, a.test, a.seed, dict(x.split("=", 1) for x in a.set), a.wave)
    text = (d / "run.log").read_text(encoding="utf-8", errors="replace")
    keep, tb = [], False
    for line in text.splitlines():
        if a.log:
            keep.append(line)
        elif not LOGLINE.match(line) and not line.startswith(("VCD", "FST", " " * 20)) and "$finish" not in line:
            keep.append(line)
    print("\n".join(t for t in keep if t.strip()))
    for name, (ok, why) in res.items():
        print(f"  {'通过' if ok else '没通过'}  {name}" + (f"：{why}" if why else ""))
    if not res:                                                  # 一个测试都没有跑起来，绝不能算通过
        print("\n".join(text.splitlines()[-15:]))
        print(f"FAIL  {a.module}：没有任何测试真正运行过")
        return 1
    if a.wave:                                                   # 两种仿真器记录的格式不同，统一成 VCD
        vcd = HERE / "build" / f"{a.module}.vcd"
        if a.sim == "icarus":
            subprocess.run(["fst2vcd", "-f", str(d / f"{top}.fst"), "-o", str(vcd)], check=True)
        else:
            vcd.write_bytes((d / "dump.vcd").read_bytes())
        print(f"  波形在 {vcd.relative_to(HERE)}")
    bad = sum(not ok for ok, _ in res.values())
    print(f"FAIL  {a.module}：{len(res)} 个测试里 {bad} 个没通过" if bad else f"PASS  {a.module}：{len(res)} 个测试全部通过")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

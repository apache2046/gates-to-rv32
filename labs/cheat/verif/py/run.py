"""编译一个设计，运行 cocotb 测试。cocotb 装在工具合集自带的 Python 里，所以用 tabbypy3 启动：

    tabbypy3 -B verif/py/run.py rtl/fifo.sv [icarus|verilator]
"""
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from cocotb_tools.runner import get_runner

HERE = Path(__file__).resolve().parent
SUITE = Path(sys.executable).resolve().parents[1]           # 工具合集的根目录
dut, sim = Path(sys.argv[1]).resolve(), (sys.argv[2:] or ["icarus"])[0]
top = re.search(r"^module (\w+)", dut.read_text(encoding="utf-8"), re.M)[1]
work = HERE.parents[1] / "build" / f"py_{sim}_{dut.stem}"

# 不把 py3bin 放在最前面，Verilator 找来的 python3 起不来
os.environ["PATH"] = f"{SUITE}/py3bin{os.pathsep}{os.environ['PATH']}"
sys.path.insert(0, str(HERE))                               # 仿真里的 Python 从这里找测试
env = {"DYLD_FALLBACK_LIBRARY_PATH": f"{SUITE}/lib"} if sys.platform == "darwin" else {}
env["PYTHONDONTWRITEBYTECODE"] = "1"                        # 不留下 __pycache__

runner = get_runner(sim)
runner.build(sources=[dut], hdl_toplevel=top, build_dir=work, always=True, clean=True,
             timescale=("1ns", "1ps"), log_file=work.parent / f"{work.name}.build.log",
             build_args=["-Wno-fatal"] if sim == "verilator" else [])
xml = work / "results.xml"
try:
    runner.test(hdl_toplevel=top, hdl_toplevel_lang="verilog", test_module="test_stream",
                build_dir=work, test_dir=work, seed=1, extra_env=env,
                results_xml=str(xml), log_file=work / "run.log")
except SystemExit:
    pass                                                    # 对错看 results.xml，不看它怎样退出

cases = list(ET.parse(xml).getroot().iter("testcase")) if xml.exists() else []
ran = [c for c in cases if c.find("skipped") is None]       # 没有选中的也在里面
failed = 0
for c in ran:
    why = [b.get("error_msg") or b.get("message") or ""
           for b in c if b.tag in ("failure", "error")]
    failed += bool(why)
    first = why[0].splitlines()[0] if why else ""
    print(f"{'没通过' if why else '通过'}  {c.get('name')}  {first}".rstrip())
ok = bool(ran) and failed == 0                              # 一个都没有跑，也算失败
skipped = f"，跳过 {len(cases) - len(ran)} 个" if len(cases) > len(ran) else ""
print(f"{'PASS' if ok else 'FAIL'}  {dut.stem}：跑了 {len(ran)} 个测试{skipped}")
sys.exit(0 if ok else 1)

"""asic/gds 的自检（make check）：没有版图也能查的先查，有版图的再查版图。只用标准库。

    python3 tools/gds_check.py

不用版图：练习的参考答案，四个设计的 RTL 仿真，上电复位的两个实验，和一处故意弄坏的（应当查得出来）。
要有计数器的版图（make gds D=counter，不到一分钟）：另外两道练习、sign-off 的每一项、门级仿真、等价性，也各弄坏一处。
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import ROOT  # noqa: E402
from gds import sram_missing, NO_SRAM, BUILD, GDS, finished  # noqa: E402

PY = [sys.executable, "-B"]


def main() -> int:
    bad, n = 0, 0

    def go(what: str, cmd: list[str], want: str = "PASS", rc: int = 0) -> None:
        """运行一条命令。rc 是应当有的退出码：弄坏的例子应当报错。"""
        nonlocal bad, n
        t = time.time()
        r = subprocess.run(cmd, cwd=GDS, capture_output=True, text=True)
        out = r.stdout + r.stderr
        ok = (r.returncode == 0) == (rc == 0) and want in out
        bad, n = bad + (not ok), n + 1
        print(f"  {'对' if ok else '★ 不对'}  {what}（{time.time() - t:.0f} s）", flush=True)
        if not ok:
            print("\n".join("      " + x[:150] for x in out.splitlines()[-8:]))

    def ex(name: str, tool: str, suffix: str) -> None:
        go(f"练习 {name} 的参考答案", [*PY, f"ex/{tool}.py", name, f"sol/{name}{suffix}"])
    tool = lambda name, *a: [*PY, str(ROOT / "tools" / name), *a]                 # noqa: E731
    for name, suffix in (("floorplan", ".txt"), ("placer", ".py")):
        ex(name, "check_gds", suffix)
    for name, suffix in (("lvs", ".txt"), ("initials", ".txt"), ("por", ".sv")):
        ex(name, "check_signoff", suffix)
    for d in ("counter", "mul", "rv32", "soc"):
        if sram_missing(d):
            print("  " + NO_SRAM)
            continue
        go(f"{d} 的 RTL 仿真", tool("gds_sim.py", d, "rtl"))
    go("上电复位：靠初值的办法，换成芯片就不行", tool("gds_reset.py", "reset/por_init.sv"), want="一个周期的复位都没有", rc=1)
    go("上电复位：用引脚的办法，哪种初值都行", tool("gds_reset.py", "reset/por_pin.sv"))
    if finished("counter"):
        ex("wirelen", "check_gds", ".py")
        ex("drcfix", "check_signoff", ".txt")
        go("计数器的 sign-off 报告", tool("gds_report.py", "signoff", "counter"), want="LVS 0")
        go("计数器的门级仿真，带延迟", tool("gds_sim.py", "counter", "sdf"))
        go("时钟太快，门级仿真应当出错", tool("gds_sim.py", "counter", "sdf", "--half", "1.6"), want="FAIL", rc=1)
        go("计数器的网表和 RTL 等价", tool("gds_equiv.py", "counter"))
        go("换错一个门，等价性检查应当出错", tool("gds_equiv.py", "counter", "--break"), want="不等价", rc=1)
    else:
        print("  还没有版图，跳过和版图有关的几项：先运行 make gds D=counter")
    print(f"{'FAIL' if bad else 'PASS'}  asic/gds：查了 {n} 项，{bad} 项不对" + ("" if finished("rv32") else f"（{BUILD.name}/ 里还没有处理器的版图，不要紧）"))
    return 1 if bad else 0


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(__doc__)
        sys.exit(0)
    sys.exit(main())

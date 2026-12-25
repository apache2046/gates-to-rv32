"""提速题的检查：先看功能，再综合（图快的配方，典型角），交给 OpenSTA 看最短的周期有没有降到要求以下。

    python3 ex/tb_fast.py 名字 ex/名字.sv 1.60 --ref ex/名字_ref.sv      功能：证明和标准的那一份等价（触发器要一一对应）
    python3 ex/tb_fast.py 名字 ex/名字.sv 1.75 --sim ex/tb_名字.sv       功能：用测试台仿真
"""
import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import sta  # noqa: E402  （它把 tools/ 加进了搜索路径）
import libview  # noqa: E402
import netcmp  # noqa: E402
from env import tool_env  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("name")
ap.add_argument("file")
ap.add_argument("limit", type=float)
ap.add_argument("--ref")
ap.add_argument("--sim")
a = ap.parse_args()
work = HERE / "build" / f"ex_{a.name}"
work.parent.mkdir(exist_ok=True)


def fail(why: str) -> None:
    print(why)
    print(f"FAIL  {a.name}")
    sys.exit(1)


if a.sim:
    vvp = work.with_suffix(".vvp")
    r = subprocess.run(["iverilog", "-g2012", "-Wall", "-s", Path(a.sim).stem, "-o", str(vvp), a.file, a.sim], cwd=HERE, env=tool_env(), capture_output=True, text=True)
    if r.returncode:
        fail("编译没有通过：\n" + (r.stdout + r.stderr)[-1200:])
    r = subprocess.run(["vvp", "-n", str(vvp)], cwd=HERE, env=tool_env(), capture_output=True, text=True)
    print("仿真：" + "\n      ".join(x for x in r.stdout.splitlines() if not x.startswith(("FATAL", "    ")) and "$finish" not in x))
    if r.returncode or "PASS" not in r.stdout:
        fail("功能不对，先不看快慢")
else:
    gold = netcmp.prepare(HERE, a.ref, work.with_name(work.name + "_ref.json"), None, a.name)
    mine = netcmp.prepare(HERE, a.file, work.with_name(work.name + "_mine.json"), None, a.name)
    ok, msg = netcmp.compare(HERE, work, gold, mine)
    print("功能：" + ("和标准的那一份等价，在任何输入下都相同" if ok else "和标准的那一份不一样"))
    if not ok:
        fail("\n".join("  " + m.replace("网表", "你的电路").replace("RTL", "标准") for m in msg))

kind = "sol" if a.file.startswith("sol") else "ex"
libview.P = sta.P
opt = argparse.Namespace(pdk="sky130", corner="tt", recipe="speed", target=1000, adder="", icg=False, enflop=False, only="", set=None)
s = sta.asic.Job(sta.asic.Design(f"{kind}_{a.name}", a.name, [str((HERE / a.file).relative_to(sta.ROOT))], [], "练习"), opt).run()
out = sta.run(f"ex_{kind}_{a.name}", [f"read_liberty {sta.pdks.corner_file(sta.P, 'tt')}", f"read_verilog {sta.ROOT / s['verilog']}", f"link_design {a.name}", "create_clock -name clk -period 10 [get_ports clk]",
                                      "set p [lindex [find_timing_paths -path_delay max] 0]",
                                      'puts "@@ [expr 10 - [get_property $p slack]] [get_full_name [get_property $p startpoint]] [get_full_name [get_property $p endpoint]]"'])
need, start, end = next(t for t in out.splitlines() if t.startswith("@@")).replace("\\", "").split()[1:]
tidy = lambda x: x.rsplit("/", 1)[0].removesuffix("_reg")
print(f"时序：最短的周期 {float(need):.2f} ns，最慢的路 {tidy(start)} → {tidy(end)}；要求 {a.limit:.2f} ns。面积 {s['area']:,.0f} µm²")
if float(need) > a.limit:
    fail(f"还慢 {float(need) - a.limit:.2f} ns")
print(f"PASS  {a.name}")

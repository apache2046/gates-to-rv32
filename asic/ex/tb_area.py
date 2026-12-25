"""面积题的检查：先看功能，再综合到 sky130，看面积有没有降到上限以下。

    python3 ex/tb_area.py 名字 --file ex/名字.sv --top 顶层模块 --limit 上限  --ref ex/名字_ref.sv [--extra 两边都要的文件]    功能：证明和标准的那一份等价
    python3 ex/tb_area.py 名字 --file ex/名字.sv --top 顶层模块 --limit 上限  --sim ex/tb_名字.sv [--icg]                      功能：用测试台仿真
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

ASIC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ASIC.parent / "tools"))
import asic  # noqa: E402
import libview  # noqa: E402
import netcmp  # noqa: E402
import pdks  # noqa: E402
from env import tool_env  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("name")
ap.add_argument("--file", required=True)
ap.add_argument("--ref")
ap.add_argument("--sim")
ap.add_argument("--icg", action="store_true", help="综合时打开时钟门控")
ap.add_argument("--top", required=True)
ap.add_argument("--limit", type=float, required=True)
ap.add_argument("--extra", default="")
a = ap.parse_args()

work = ASIC / "build" / f"ex_{a.name}"
work.parent.mkdir(exist_ok=True)
extra = a.extra.split()
if a.sim:
    vvp = work.with_name(work.name + ".vvp")
    r = subprocess.run(["iverilog", "-g2012", "-Wall", "-s", Path(a.sim).stem, "-o", str(vvp), a.file, a.sim], cwd=ASIC, env=tool_env(), capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"编译没有通过：\n{(r.stdout + r.stderr)[-1200:]}\nFAIL  {a.name}")
    r = subprocess.run(["vvp", "-n", str(vvp)], cwd=ASIC, env=tool_env(), capture_output=True, text=True)
    lines = [x for x in r.stdout.splitlines() if not x.startswith(("FATAL", "    "))]
    print("仿真：" + "\n      ".join(lines))
    if r.returncode or "PASS" not in r.stdout:
        print(f"FAIL  {a.name}")
        sys.exit(1)
gold = None if a.sim else netcmp.prepare(ASIC, " ".join(extra + [a.ref]), work.with_name(work.name + "_ref.json"), None, a.top)
mine = None if a.sim else netcmp.prepare(ASIC, " ".join(extra + [a.file]), work.with_name(work.name + "_mine.json"), None, a.top)
ok, msg = (True, []) if a.sim else netcmp.compare(ASIC, work, gold, mine)
if not a.sim:
    print("功能：" + ("和标准的那一份等价，在任何输入下都相同" if ok else "和标准的那一份不一样"))
if not ok:
    print("\n".join("  " + m.replace("网表", "你的电路").replace("RTL", "标准") for m in msg))
    print(f"FAIL  {a.name}")
    sys.exit(1)

kind = "sol" if a.file.startswith("sol") else "ex"
files = [re.sub(r"^\.\./", "", f) for f in extra] + [f"asic/{a.file}"]
opt = argparse.Namespace(pdk="sky130", corner="tt", recipe="area", target=1000, adder="", icg=a.icg, enflop=False, only="", set=None)
libview.P = pdks.get("sky130")
s = asic.Job(asic.Design(f"{kind}_{a.name}", a.top, files, [], "练习"), opt).run()
good = s["area"] <= a.limit
print(f"面积：{s['area']:,.0f} µm²（{s['n_cells']:,} 个单元，其中触发器 {s['n_seq']:,} 个），上限 {a.limit:,.0f}")
print(f"{'PASS' if good else 'FAIL'}  {a.name}" + ("" if good else f"：还要再小 {s['area'] - a.limit:,.0f} µm²"))
sys.exit(0 if good else 1)

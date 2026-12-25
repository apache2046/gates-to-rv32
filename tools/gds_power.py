"""功耗：默认的假设，和真的程序跑起来的翻转，各算一遍。只用标准库；计算由 OpenSTA 做。

    python3 tools/gds_power.py rv32 [--tag run]

功耗的大头是翻转：一条线每翻一次，就给它的电容充一次电或放一次电。翻得多勤，工具不知道：
    默认    假设每个输入平均十拍翻转一次，再顺着门电路往里推算
    实测    在门级网表上跑一遍 prog.hex，把每一条线的波形记下来（VCD），数出真的翻了多少次
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import ROOT  # noqa: E402
from gds import need_final, BUILD  # noqa: E402
from gds_report import sta  # noqa: E402

GROUPS = [("Sequential", "触发器"), ("Combinational", "组合逻辑"), ("Clock", "时钟树"), ("Total", "合计")]


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    design = argv[0]
    tag = argv[argv.index("--tag") + 1] if "--tag" in argv else "run"
    need_final(design, tag)
    fin = BUILD / design / tag / "final"
    nl = next((fin / "nl").glob("*.nl.v"))
    vcd = BUILD / design / "sim" / f"{tag}_all.vcd"
    r = subprocess.run([sys.executable, "-B", str(ROOT / "tools" / "gds_sim.py"), design, "gate", "--tag", tag, "--vcd", str(vcd), "+all"], capture_output=True, text=True)
    if r.returncode:
        sys.exit("门级仿真没有通过：\n" + r.stdout + r.stderr)
    out = sta(BUILD / design / tag, "nom_tt_025C_1v80", f"""puts "== default"
report_power -digits 6
read_vcd -scope tb/dut {{{vcd}}}
puts "== vcd"
report_power -digits 6""")
    hit = re.search(r"Annotated (\d+) pin activit", out)
    pins = nl.read_text().count("    .")                      # 网表里单元引脚的个数，粗略数一下
    if not hit or int(hit[1]) < pins / 2:                        # 波形没有对上网表时，两栏会一模一样，看着像真的
        sys.exit(f"波形没有用上：网表约 {pins} 个引脚，只对上 {hit[1] if hit else 0} 个")
    part = {}
    for name in ("default", "vcd"):
        m = re.search(rf"== {name}\n(.*?)(?=\n== |\Z)", out, re.S)
        rows = {g[0]: list(map(float, g[1:5])) for g in re.findall(r"^(\w+)\s+([\d.e+-]+)\s+([\d.e+-]+)\s+([\d.e+-]+)\s+([\d.e+-]+)", m[1] if m else "", re.M)}
        if "Total" not in rows:
            sys.exit("OpenSTA 没有给出功耗：\n" + out[-2000:])
        part[name] = rows
    print(f"{design}（{tag}），典型的 corner：1.8 V、25 °C，单位毫瓦；波形对上了 {int(hit[1]):,} 个引脚")
    print("              默认假设    跑程序实测")
    for g, zh in GROUPS:
        if g in part["default"]:
            print(f"  {zh}{'　' * (5 - len(zh))}{part['default'][g][3] * 1e3:9.3f}    {part['vcd'].get(g, [0] * 4)[3] * 1e3:9.3f}")
    print(f"  波形文件 {vcd.stat().st_size / 1e6:.0f} MB，算完可以删：{vcd.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

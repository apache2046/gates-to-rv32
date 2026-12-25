"""版图一动不动，换一份约束，再查一遍时序。只用标准库；时序由 OpenSTA 算，线的电阻电容用版图里提取的。

    python3 tools/gds_recheck.py rv32 split8.sdc [--tag first]

约束文件在设计目录里找。同一颗芯片，问的问题不同，得到的 slack 就不同：报告是对约束的回答，不是对芯片的评价。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gds import BUILD, GDS, need_final  # noqa: E402
from gds_report import load, num, sta, table  # noqa: E402

CORNERS = ("max_ss_100C_1v60", "nom_ss_100C_1v60", "nom_tt_025C_1v80", "nom_ff_n40C_1v95")


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    design, tag = argv[0], argv[argv.index("--tag") + 1] if "--tag" in argv else "run"
    sdc = GDS / "designs" / design / argv[1]
    if not sdc.is_file():
        sys.exit(f"没有约束文件 designs/{design}/{argv[1]}")
    need_final(design, tag)
    run = BUILD / design / tag
    m, rows = load(run), []
    for c in CORNERS:
        out = sta(run, c, "report_checks -path_delay max -format full_clock_expanded -digits 3", sdc=sdc)
        slack, end = re.search(r"(-?[\d.]+)\s+slack \(", out), re.search(r"^Endpoint: (\S+)", out, re.M)
        if not slack:
            sys.exit("OpenSTA 没有给出路径：\n" + out[-1200:])
        rows.append([c, num(m.get(f"timing__setup__ws__corner:{c}"), 3, True), num(slack[1], 3, True), end[1]])
    print(f"{design}（{tag}）：版图不变，只换约束；setup slack，单位 ns")
    print(table(["corner", "签核用的约束", argv[1], "最紧的终点"], rows))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

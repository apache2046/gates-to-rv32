"""装“整颗芯片”那一章用的东西：带焊盘、SRAM 和完整规则文件的 IHP SG13G2 工艺库，加上把晶体管模型编译给 ngspice 的 openvaf-r。

    python3 tools/setup.py --chip          下载约 580 MB，装好占 430 MB
    python3 tools/setup.py --chip --check  只看要下载什么

布局布线的工具和“从网表到版图”那一章是同一套，已经装过就不会再下。
“综合到标准单元”用的 --ihp 只有时序库，几兆字节，做不了版图；两边各装各的，互不影响。
"""
from __future__ import annotations

import setup_gds


def main(check: bool = False) -> int:
    return setup_gds.main(["--ihp", "--spice", *(["--check"] if check else [])])


if __name__ == "__main__":
    raise SystemExit(main())

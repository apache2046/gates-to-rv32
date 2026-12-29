#!/usr/bin/env python3
"""make check：正文里的每一种检查各跑一遍，再拿故意弄坏的东西去试，确认检查真的会说“不对”。"""
from __future__ import annotations

import os
import re
import subprocess
import sys

from lib import B, HERE, ROOT

bad = 0


def run(args: list[str], timeout: int = 900) -> tuple[int, str]:
    r = subprocess.run([sys.executable, "-B", *args], cwd=HERE, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=timeout)
    return r.returncode, r.stdout + r.stderr


def expect(title: str, args: list[str], want: str, fails: bool = False) -> None:
    """want：输出里必须有的正则。fails=True：这一次应当失败。"""
    global bad
    rc, out = run(args)
    good = bool(re.search(want, out, re.M)) and (rc != 0) == fails
    bad += not good
    print(("PASS  " if good else "FAIL  ") + title)
    if not good:
        print("      " + "\n      ".join(out.strip().splitlines()[-8:]))


def main() -> int:
    if hasattr(os, "nice"):
        os.nice(5)
    B.mkdir(exist_ok=True)
    expect("晶体管搭出来的功能和 Liberty 写的一致", ["net.py", "--verify"], r"^PASS")
    expect("  每个单元接错一只管子：大多数会被发现", ["net.py", "--verify", "--break"], r"组合单元 338 个.*抓住 2\d\d 个")
    expect("单元的宽度不小于按规矩算出来的", ["euler.py", "--width"], r"^PASS")
    expect("从版图认出来的晶体管和存着的一致（没有完整的 PDK 时跳过）", ["extract.py", "--check"], r"^(PASS|没有安装)")
    expect("几种拼法的真值表和原来的单元相同", ["bargain.py", "a21bo_1", "or4b_1", "xor3_1"], r"^PASS")
    fa = (HERE / "bugs/fa_polarity.txt").read_text(encoding="utf-8").strip().splitlines()[-1]
    expect("  进位的极性弄反的全加器会被发现", ["mini.py", "co, s = fa_1(a, b, ci)", fa], r"^FAIL", fails=True)
    for n in ("who", "row", "trap"):
        expect(f"  练习 {n}：看上去差不多的错误答案会被发现", ["judge.py", n, "bugs"], r"^FAIL", fails=True)
    expect("  练习 trap：拼法全对、重负载那一问答错，会被发现", ["judge.py", "trap", "bugs/heavy"], r"^FAIL", fails=True)
    expect("库单元和拼法的交叉点：and3b_1 被反超，or3b_1 一直领先", ["cross.py"], r"and3b_1 .* fF 以下拼的，以上库单元(.*\n)*(.*\n)*PASS")
    expect("逻辑努力：边沿由前一级送来时，或非门的 g 和课本差不到一成", ["effort.py", "table"], r"nor2_1 .* B +1\.[5-8]\d(.*\n)*  nor4_1 .* D +(2\.[7-9]|3\.[0-2])\d")
    expect("另外几套库的数据读得出来，hs 最快", ["sisters.py"], r"^  hs .*\n(.*\n)*  hdll ")
    if (ROOT / ".tools/pdk/ihp_sg13g2").is_dir():
        expect("三套库的单元种类；只留 IHP 有的，sky130 会变大", ["catalogue.py"], r"sky130 +428 +77(.*\n)*  sky130 +剩 \d+ 种，平均从 3\.00 涨到 3\.1")
    else:
        expect("sky130 有多少种单元", ["catalogue.py"], r"sky130 +428 +77")
        print("跳过  和另外两套库比单元种类：先运行 python3 tools/setup.py --ics55 --ihp")

    if not (ROOT / ".tools/pdk/sky130_spice").is_dir():
        print("跳过  ngspice 的几项：没有晶体管模型，先运行 python3 tools/setup_spice.py")
    else:
        expect("nand2_1 用提取网表仿真，和库里相差不大", ["sim.py", "nand2_1", "A", "--how", "pex"], r"pex +B=1 +[\d.]+（ *[+-]\d%）")
        expect("a21oi_1 自己做的 Liberty 和工厂的相差不大", ["char.py"], r"^PASS")
        mine = B / "my_a21oi_1.lib"
        keep = mine.read_text(encoding="utf-8")
        mine.write_text(keep.replace("cell_rise (t)", "cell_X (t)").replace("cell_fall (t)", "cell_rise (t)").replace("cell_X (t)", "cell_fall (t)"), encoding="utf-8")
        expect("  上升和下降两张表对调，会被发现", ["char.py", "--compare"], r"^FAIL", fails=True)
        mine.write_text(keep, encoding="utf-8")
    print("PASS  check.py" if not bad else f"FAIL  check.py：{bad} 项不对")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""计数器多了反而更差，是不是因为开机清表要更久？做个对照实验。

    python3 clear.py（make startup）        divide 这个程序，1024 个和 4096 个计数器；再换上一份“仿真开始时表就已经清好”的 bpred.sv

复位以后，预测器每个周期清一项，清完之前一律不猜。对照的那一份只清 1024 个周期，
其余的在仿真开始时就填好（initial，只有仿真里能这样写），别的一个字都没有改。
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rtl  # noqa: E402

B = Path("build")
WAS = "            assign clearing = !clear_cnt[CW];\n"
NOW = """            assign clearing = !clear_cnt[CW] && !clear_cnt[10];
            initial for (int i = 0; i < PHT_ENTRIES; i++) u_pht.mem[i] = 2'b01;
"""

source = (HERE.parents[1] / "cpu/sys/rtl/bpred.sv").read_text(encoding="utf-8")
if source.count(WAS) != 1:
    raise SystemExit("cpu/sys/rtl/bpred.sv 清表的那一行变了，clear.py 要跟着改")
quick = B / "cleared/bpred.sv"
quick.parent.mkdir(parents=True, exist_ok=True)
if not quick.exists() or quick.read_text(encoding="utf-8") != source.replace(WAS, NOW):
    quick.write_text(source.replace(WAS, NOW), encoding="utf-8")
for what, swap in (("照常清空", None), ("提前清好", ("bpred", quick))):
    for n in (1024, 4096):
        r = rtl.run("divide", rtl.config(3, f"PHT_ENTRIES={n}"), swap)
        print(f"{n} 个计数器，{what}：猜错 {rtl.wrong(r):>3} 次，MPKI {1000 * rtl.wrong(r) / r['instructions']:5.1f}，一共 {r['cycles']:,} 个周期")

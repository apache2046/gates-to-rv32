#!/usr/bin/env python3
"""综合时不许把展开器和后面的译码器揉在一起，整颗核要多少资源，能跑多快？

    python3 keep.py            布线 3 次，一两分钟
    python3 keep.py --json     输出给画表用的数据

和 ../mext/fpga.py --core off_fastmul,C_EXT=1 --seeds 3 只差一处：展开器这个模块挂上了 keep_hierarchy 的记号，
综合器就不拆它的边界，里面和外面各化简各的。
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "mext"))
import fpga  # noqa: E402
from fpga import flow  # noqa: E402

fpga.HERE = HERE                                        # 产物放进本目录的 build/
KEEP = "hierarchy -top synth_sys; setattr -mod -set keep_hierarchy 1 rvc;"


def synth(tag: str, params: dict[str, int], extra: str = "") -> None:
    files = " ".join(f"../../cpu/sys/{f}" for f in flow.RTL) + " ../../cpu/sys/tb/synth_sys.sv"
    fpga.run(["yosys", "-q", "-p", f"read_verilog -sv -DSYNTHESIS {files}; {flow.chparams(params, 'synth_sys')} {extra} synth_ecp5 -top synth_sys -json build/{tag}.json"])


def main() -> int:
    (HERE / "build").mkdir(exist_ok=True)
    synth("keep_rvc", flow.parse("off_fastmul,C_EXT=1")[1], KEEP)
    synth("keep_empty", {"EMPTY": 1})                   # 外壳自己占的，量出来减掉
    with ThreadPoolExecutor(3) as pool:
        got = list(pool.map(lambda seed: fpga.place("keep_rvc", seed, 80), (1, 2, 3)))
    speeds, used, shell = sorted(f for f, _ in got), got[0][1], fpga.place("keep_empty", 1, 80)[1]
    r = {"mhz": speeds[1], "all": speeds, "LUT": used["LUT"] - shell["LUT"], "FF": used["FF"] - shell["FF"]}
    if "--json" in sys.argv[1:]:
        print(json.dumps(r))
    else:
        print(f"有 C 扩展，保留展开器的边界  最高 {r['mhz']:.1f} MHz（3 个种子：{speeds[0]:.1f} – {speeds[-1]:.1f}）；{r['LUT']} 个查找表，{r['FF']} 个触发器")
    return 0


if __name__ == "__main__":
    sys.exit(main())

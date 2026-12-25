"""序列检测器（参考答案）用不同的归纳深度去证明：python3 -B seq_k.py 3"""
from __future__ import annotations

import sys

import judge

k = int(sys.argv[1])
got, where = judge.sby(f"seq_k{k}", "seq101_fv", [("dut.sv", "seq101.sv"), ("fv.sv", "sol/seq101_fv.sv")], "prove", k)
print(f"depth {k}：" + {"PASS": "归纳证明成立", "UNKNOWN": f"UNKNOWN，递推那一步停在 {where}"}.get(got, f"{got} {where}"))

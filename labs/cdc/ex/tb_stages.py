#!/usr/bin/env python3
"""检查 stages.py：python3 ex/tb_stages.py ex/stages.py。
不直接比答案，而是用 mtbf.py 的公式验算：你给的级数，风险要在限度以内；再少一级，风险就要超过限度。"""
import importlib.util
import math
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import mtbf  # noqa: E402

spec = importlib.util.spec_from_file_location("answer", sys.argv[1])
answer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(answer)


def risk_of(k: int, fc: float, fd: float, f: dict, count: int, years: float) -> float:
    lg = mtbf.lg_mtbf(fc, fd, f["tau"], f["tw"], mtbf.settle_of(fc, k, f), count)
    x = years * mtbf.YEAR / 10 ** min(lg, 300)          # 这些年里平均出错几次
    return -math.expm1(-x)


def main() -> int:
    rng = random.Random(20)
    cases = [(100, 10, "ss", 1, 10, 0.01), (200, 10, "ss", 1000, 10, 0.01), (400, 10, "ss", 1000, 10, 0.01), (400, 10, "tt", 1000, 10, 0.01)]
    cases += [(rng.choice([50, 100, 150, 200, 300, 400, 500, 600]), rng.choice([0.1, 1, 10, 50]), rng.choice(["tt", "ss", "ff"]), rng.choice([1, 100, 10000]),
               rng.choice([1, 10, 20]), rng.choice([0.1, 0.01, 1e-4])) for _ in range(60)]
    bad = 0
    for n, (fc, fd, corner, count, years, limit) in enumerate(cases):
        f = mtbf.FLOP[corner]
        k = answer.stages(fc, fd, f, count, years, limit)
        have, less = risk_of(k, fc, fd, f, count, years), risk_of(k - 1, fc, fd, f, count, years)
        ok = have <= limit and (k == 2 or less > limit)
        bad += not ok
        if n < 4 or (not ok and bad <= 3):
            why = "" if ok else f"，风险 {have:.1g} 超过了 {limit:g}" if have > limit else f"，少一级也够（风险 {less:.1g}）"
            print(f"  {'对  ' if ok else '不对'}  {fc} MHz、工艺角 {corner}、{count} 个、{years} 年、风险 {limit:g}：{k} 级{why}")
    print(f"FAIL  stages：{len(cases)} 组里有 {bad} 组不对" if bad else f"PASS  stages：{len(cases)} 组都对")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

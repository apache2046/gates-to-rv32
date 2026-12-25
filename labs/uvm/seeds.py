#!/usr/bin/env python3
"""随机测试靠不靠得住：random_test 换许多个种子，看每个错误抓住几次。

    python3 -B seeds.py [种子的个数]          make seeds

三个错误各有各的脾气，每个都跑两种长度。程序由 make 编译好，这里只换 +dut= 和种子。
"""
from __future__ import annotations

import concurrent.futures as cf
import sys

from hunt import pad, run

BUGS = [("错误 1", "tmr_reset"), ("错误 2", "tmr_load8"), ("错误 5", "tmr_lost")]
SIZES = (1000, 10000)


def main() -> int:
    seeds = range(1, 1 + int(sys.argv[1] if len(sys.argv) > 1 else 20))
    workers = 6
    jobs = [(d, n, s) for _, d in BUGS for n in SIZES for s in seeds]
    with cf.ThreadPoolExecutor(workers) as pool:
        ok = dict(zip(jobs, pool.map(lambda j: run("tmr", "random_test", j[0], j[1], j[2], [])[0], jobs)))
    print(pad(f"random_test 换 {len(seeds)} 个种子", 34) + "".join(pad(f"{n} 笔", 14) for n in SIZES))
    for label, d in BUGS:
        print("  " + pad(label, 10) + pad(d, 22) + "".join(pad(f"抓住 {sum(not ok[(d, n, s)] for s in seeds)}", 14) for n in SIZES))
    return 0


if __name__ == "__main__":
    sys.exit(main())

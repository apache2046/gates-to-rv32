#!/usr/bin/env python3
"""工具交出来的网表，结构一点不动，只重新挑一遍大小号（也允许换等价的脚、加减缓冲器），还能省多少？

    python3 resize.py            每道题最紧的那一档时间，几分钟

工具那一方：rtl/ 里的写法，每种综合 604 次，挑赶得上或者差一点赶上的十来份。重新挑大小号用的是 ../gate/tune.py：随机换一下，变小就留下。
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib"), str(HERE.parent / "structure"), str(HERE.parent / "gate")]
import arena as A  # noqa: E402
import cellnet as C  # noqa: E402


def main() -> int:
    import toolside
    import tune
    ok = True
    print("        时间      工具交来      只调大小号")
    for top, (_, limits, _) in A.PROBLEMS.items():
        t, first, best = limits[-1], None, None
        for f in sorted(A.RTL.glob(f"{top}*.sv")):
            if f.stem in ("med3_signed", "med3_rare"):
                continue
            rows = toolside.sweep(f"arena_{f.stem}", [str(f.relative_to(C.ROOT))], top)
            fit = sorted((r for r in rows if r["delay"] <= t), key=lambda r: r["area"])
            if fit and (not first or fit[0]["area"] < first[0]):
                first = (fit[0]["area"], fit[0]["delay"])
            near = {id(r): r for r in fit[:4] + sorted((r for r in rows if r["delay"] <= 1.5 * t), key=lambda r: r["area"])[:4]}
            for r in near.values():
                for x in tune.tune(r["net"], [t], moves=200_000):
                    if x["delay"] <= t and (not best or x["area"] < best[0]):
                        best = (x["area"], x["delay"], x["net"])
        e = A.judge(top, best[2])[0]
        ok &= not e
        print(f"{top:<8}{t} ps   {first[0]:.0f} @{first[1]:.0f}     {best[0]:.0f} @{best[1]:.0f}   {100 * (best[0] / first[0] - 1):+.0f}%{'  ' + e if e else ''}", flush=True)
    print("PASS  四份都过了裁判" if ok else "FAIL")
    return int(not ok)


if __name__ == "__main__":
    sys.exit(main())

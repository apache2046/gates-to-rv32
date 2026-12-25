#!/usr/bin/env python3
"""make check：把这一章的结论各抽查一项，再确认几份故意弄坏的确实会被看出来。全程不到一分钟。"""
from __future__ import annotations

import math
import os
import subprocess
import sys

import chain
import energy
import ff
import leak
import sizing
import sram
from char import characterise
from spicelib import HERE, lookup, table

bad = 0


def expect(good: bool, what: str) -> None:
    global bad
    bad += not good
    print(("ok    " if good else "FAIL  ") + what)


def delay() -> tuple[float, float]:
    """inv_1 在 53 ps / 9.52 fF 那一格，下降、上升延迟和库里相差多少（%）。"""
    s, c = 0.0531329, 0.00952062
    r = characterise("inv_1", "A", [s], [c])
    return tuple(100 * (r[k][0][0] / lookup(table("inv_1", "Y", "A", k), s, c) - 1) for k in ("cell_fall", "cell_rise"))


def main() -> int:
    f, r = delay()
    expect(abs(f) < 6 and abs(r) < 6, f"inv_1 的延迟和库里相差 {f:+.1f}%（下降）、{r:+.1f}%（上升），都在 6% 以内")
    # 反例：照抄 SA = 75000.2 的网表必须露馅
    p = subprocess.run([sys.executable, "-B", "-c", "import check; print(*check.delay())"], cwd=HERE, env={**os.environ, "SA": "raw"}, stdout=subprocess.PIPE, text=True)
    f, r = map(float, p.stdout.split())
    expect(r > 20, f"故意不处理 SA、SB：上升延迟相差 {r:+.1f}%，看得出来")

    v = {w: sizing.vtc(w) for w in (0.42, 1.0, 4.2)}
    expect(v[0.42]["vm"] < v[1.0]["vm"] < v[4.2]["vm"], "P 管越宽，翻转点越高：" + "、".join(f"{x['vm']:.3f}" for x in v.values()) + " V")

    s, t = chain.ring(5), chain.by_table(chain.pin_cap())
    expect(abs(s["stage"] / t["fo4"] - 1) < 0.15, f"5 级环形振荡器每级 {s['stage']:.1f} ps，查表估 {t['fo4']:.1f} ps，差在 15% 以内")

    a, b = ff.simulate([200.0, 60.0], rise=False)
    expect(not math.isnan(a) and math.isnan(b), f"触发器：D 早 200 ps 存对了（时钟到 Q {a:.0f} ps），只早 60 ps 就存错")

    e = energy.cycle([(0.05, 0.05), (0.05, 0.1)])
    k = (e[1]["rise"] + e[1]["fall"] - e[0]["rise"] - e[0]["fall"]) / 50
    expect(abs(k / 1.8 ** 2 - 1) < 0.01, f"负载每多 1 fF，一次来回多花 {k:.3f} fJ，V² = 3.240")

    good, fake = leak.states("inv_1"), leak.states("inv_1", gmin="option gmin=1e-12")
    expect(fake["0"] > 10 * good["0"], f"inv_1 输入 0 的漏电：{1000 * good['0']:.2f} pW；用默认的 gmin 会得到 {1000 * fake['0']:.2f} pW")

    rd, wr, half = sram.read(sram.STOCK), sram.write(sram.STOCK), sram.write(sram.STOCK, vbl=1.0)
    expect(rd["ok"] and wr["ok"] and not half["ok"], "SRAM 位元：读完不翻，写得进去；位线只拉到 1.0 V 就写不进去")
    m = {w: sram.butterfly(1.8, {"pd": 0.42, "pg": w, "pu": 0.42})["read"]["snm"] for w in (0.42, 1.26)}
    expect(m[0.42] > m[1.26], f"传输管从 0.42 加宽到 1.26 µm，读噪声容限从 {1000 * m[0.42]:.0f} 降到 {1000 * m[1.26]:.0f} mV")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

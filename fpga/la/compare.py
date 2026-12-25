"""芯片自己录的波形，和仿真器录的一样吗？逐个周期、逐根信号对。

    python3 compare.py build/lascope.log build/lascope.vcd

仿真器的波形里一个周期是 10 ns，第 0 个周期从 0 ns 开始（soc/Makefile 的 wave-%）。
两边怎样对齐：分析仪里触发的那个样本，就是仿真波形里它开始记以后第一次 trap 从 0 变 1 的那个周期。
"""
import re
import sys
from pathlib import Path

import la2vcd

# 探头的名字 → 仿真波形里的名字
SIM = {"irq_external": "irq_external", "irq_timer": "irq_timer", "uart_rx": "uart_rx", "uart_tx": "uart_tx", "i_valid": "i_req.a_valid", "i_ready": "i_rsp.a_ready", "i_rvalid": "i_rsp.r_valid", "d_valid": "d_req.a_valid",
       "d_ready": "d_rsp.a_ready", "d_rvalid": "d_rsp.r_valid", "d_write": "d_req.a_write", "trap": "ret.trap", "retire": "ret.valid", "pc": "ret.pc"}


def read_vcd(path: Path, want: list[str]) -> dict[str, list[int]]:
    """每个信号在每个周期的值（时钟沿之前那一刻，也就是触发器看到的）"""
    scope, ids, now, rows = [], {}, {}, {n: [] for n in want}
    with path.open(encoding="ascii", errors="replace") as f:
        for line in f:
            line = line.strip()                              # 有的版本把文件头缩进
            if line.startswith("$scope"):
                scope.append(line.split()[2])
            elif line.startswith("$upscope"):
                scope.pop()
            elif line.startswith("$var"):
                p = line.split()
                name = ".".join(scope[1:] if scope[:1] == ["TOP"] else scope) + "." + p[4]
                for n in want:
                    if name in (f"soc_top.{n}", n) or re.fullmatch(rf"(TOP\.)?soc_top\.{re.escape(n)}", name):
                        ids.setdefault(p[3], []).append(n)
            elif line.startswith("$enddefinitions"):
                break
        missing = [n for n in want if not any(n in v for v in ids.values())]
        if missing:
            sys.exit(f"仿真波形里没有 {missing}")
        end = 10                                             # 第 0 个周期在 10 ns 结束
        for line in f:
            c = line[0]
            if c == "#":
                t = int(line[1:])
                while t >= end:
                    for n in want:
                        rows[n].append(now.get(n, 0))
                    end += 10
            elif c in "01xz":
                for n in ids.get(line[1:].strip(), ()):
                    now[n] = int(c == "1")
            elif c == "b":
                v, i = line[1:].split()
                for n in ids.get(i, ()):
                    now[n] = int(v.replace("x", "0").replace("z", "0"), 2)
    return rows


def main() -> int:
    words, trig, step = la2vcd.parse(Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace"))
    sim = read_vcd(Path(sys.argv[2]), list(SIM.values()))
    trap = sim["ret.trap"]
    # 可能的对齐位置：trap 刚变成 1 的那些周期；取样本全部对得上的那一个
    best = None
    for c in (i for i in range(1, len(trap)) if trap[i] and not trap[i - 1]):
        first = c - trig * step
        if first < 0 or first + len(words) * step > len(trap):
            continue
        bad = [(i, n) for i, w in enumerate(words) for n, hi, lo in la2vcd.PROBES if w >> lo & ((1 << (hi - lo + 1)) - 1) != sim[SIM[n]][first + i * step] & ((1 << (hi - lo + 1)) - 1)]
        if best is None or len(bad) < len(best[1]):
            best = (first, bad)
    if best is None:
        print("FAIL  compare：仿真波形里找不到对应的 trap")
        return 1
    first, bad = best
    if bad:
        i, n = bad[0]
        print(f"FAIL  compare：{len(words)} 个样本 × {len(la2vcd.PROBES)} 根信号里有 {len(bad)} 处不同，第一处是第 {i} 个样本的 {n}")
        return 1
    print(f"PASS  compare：{len(words)} 个样本 × {len(la2vcd.PROBES)} 根信号，和仿真波形第 {first} – {first + len(words) * step - 1} 个周期处处相同")
    return 0


if __name__ == "__main__":
    sys.exit(main())

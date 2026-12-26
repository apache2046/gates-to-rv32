"""给书里的三张立体图准备数据（src/scenes/si_return.py、si_slot.py、si_wave.py 读它们）。

    python3 scene_data.py 目录          写三个 JSON：每个都是一张或几张网格，数字就是图上的高低
"""
import json
import math
import sys
from pathlib import Path

import ground
import line
import plane
import slot
from show import short

LINE = {"rs": 20.0, "z0": 76.3, "mm": 100.0, "tr": 0.304e-9, "end": 4.6e-9}
ACROSS, EVERY = 15, 38e-12                         # 线切成 15 段，信号走一段正好 38 ps：折痕都落在格子的对角线上


def density(flow):
    """每个格点上电流有多密（A/mm）：左右两条边的平均，和上下两条边的平均，按勾股定理合起来。
    只看大小，不看方向：电流从过孔钻进来的那一点，往四面流，不能互相抵消。"""
    nx, ny = flow.plane.nx, flow.plane.ny

    def mid(a, b):
        return (abs(a) + abs(b)) / 2
    out = []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            x = mid(flow.across[j][i - 1] if i else 0, flow.across[j][i] if i < nx else 0)
            y = mid(flow.down[j - 1][i] if j else 0, flow.down[j][i] if j < ny else 0)
            row.append(round(math.hypot(x, y), 4))
        out.append(row)
    return out


def wave(series):
    """线上各处、各个时刻的电压：往右走的波加上往左走的波。返回两张网格：格点上的，和每一格正中间的。"""
    td = LINE["mm"] * 5.70e-12
    a, b = line.line(LINE["z0"], td)
    ends = {"a": [a, line.Source(line.ramp(3.3, LINE["tr"]), LINE["rs"] + series)], "b": [b]}
    volts, n = line.run(ends, LINE["end"])[1], round(td / line.DT)
    right, left = [], []                           # 每一步从两头各自送出去的波
    for k, (va, vb) in enumerate(zip(volts["a"], volts["b"])):
        right.append(va - (left[k - n] if k >= n else 0.0))
        left.append(vb - (right[k - n] if k >= n else 0.0))

    def at(k, p):
        i, j = k - round(p * n), k - round((1 - p) * n)
        return (right[i] if i >= 0 else 0.0) + (left[j] if j >= 0 else 0.0)
    step = round(EVERY / line.DT)
    rows = range(0, len(right) - step, step)
    return {"at": [[at(k, i / ACROSS) for i in range(ACROSS + 1)] for k in rows],
            "mid": [[at(k + step // 2, (i + 0.5) / ACROSS) for i in range(ACROSS)] for k in rows[:-1]]}


def main():
    home = Path(sys.argv[1])
    board = plane.Plane(ground.NX, ground.NY, 1.5e-3)
    flows = {name: density(board.solve(ground.U, f))
             for name, f in (("dc", 0), ("mid", 30e3), ("fast", plane.INF))}
    files = {"si_return": {"trace": ground.U, "nx": ground.NX, "ny": ground.NY, **flows},
             "si_slot": {"trace": [(slot.COL, slot.TOP), (slot.COL, slot.END)], "nx": slot.NX, "ny": slot.NY, "row": 15,
                         "tip": slot.COL + 20, "whole": density(slot.cross(0)), "cut": density(slot.cross(20))},
             "si_wave": {**LINE, "every": EVERY, "open": wave(0.0), "matched": wave(LINE["z0"] - LINE["rs"])}}
    for name, data in files.items():
        (home / f"{name}.json").write_text(json.dumps(short(data), separators=(",", ":")) + "\n", encoding="utf-8")
        print(name, (home / f"{name}.json").stat().st_size, "字节")


if __name__ == "__main__":
    main()

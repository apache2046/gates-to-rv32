"""练习 tree：把触发器分成组，每组配一个门控单元。

ffs[i] = (x, y, 使能的编号)，µm。
load(下标的列表) 算出一组有多重（fF）：时钟脚加上要走的线。
规矩：每个触发器恰好在一组里；一组只能有一种使能；一组不超过 limit。
组越少、线越短越好。
骨架每种使能照编号的次序切，合规矩，可是太散。
"""


def groups(ffs, load, limit):
    out = []
    for e in sorted({f[2] for f in ffs}):
        now = []
        for i in (i for i, f in enumerate(ffs) if f[2] == e):
            if now and load(now + [i]) > limit:
                out.append(now)
                now = []
            now.append(i)
        out.append(now)
    return out

#!/usr/bin/env python3
"""两个核各跑两三步，把所有可能的先后都走一遍，看能得到哪些结果。

    python3 order.py

三种机器：
  顺序     每一步马上对所有人生效，一个核里前一步做完才做后一步
  写缓冲   写先放进自己的缓冲，过一阵才到内存；读先看自己的缓冲，再看内存
  宽松     同一个核里地址不同的两步，中间没有 fence，谁先谁后都可以
"""

# 例子：两个核的程序，以及“看上去不可能”的那个结果
TESTS = [
    ("各写一个，再读对方的", ("x=1", "r1=y"), ("y=1", "r2=x"), (0, 0)),
    ("同上，中间加 fence", ("x=1", "fence", "r1=y"), ("y=1", "fence", "r2=x"), (0, 0)),
    ("先写数据，再立旗子", ("x=1", "y=1"), ("r1=y", "r2=x"), (1, 0)),
    ("同上，两边都加 fence", ("x=1", "fence", "y=1"), ("r1=y", "fence", "r2=x"), (1, 0)),
]


def parse(text):
    if text == "fence":
        return ("fence",)
    left, right = text.split("=")
    return ("load", right, left) if left.startswith("r") else ("store", left, int(right))


def outcomes(programs, machine):
    """走遍所有走得到的状态，返回（r1, r2）的全部可能"""
    programs = [[parse(t) for t in p] for p in programs]
    start = (((), ()), ((), ()), (("x", 0), ("y", 0)), (("r1", 0), ("r2", 0)))      # 做完的步、写缓冲、内存、寄存器
    todo, seen, results = [start], {start}, set()
    while todo:
        done, buffers, memory, regs = todo.pop()
        steps = []
        for k in (0, 1):
            if buffers[k]:                                              # 缓冲里最老的一个写到内存
                (var, value), *rest = buffers[k]
                left = tuple(tuple(rest) if j == k else buffers[j] for j in (0, 1))
                steps.append((done, left, tuple(sorted({**dict(memory), var: value}.items())), regs))
            for i, op in enumerate(programs[k]):
                if i in done[k]:
                    continue
                before = [programs[k][j] for j in range(i) if j not in done[k]]     # 前面还没有做的
                if before and (machine != "宽松" or op[0] == "fence" or any(b[0] == "fence" or b[1] == op[1] for b in before)):
                    continue
                if op[0] == "fence" and buffers[k]:                     # fence 要等自己的缓冲写空
                    continue
                now = tuple(tuple(sorted(done[k] + (i,))) if j == k else done[j] for j in (0, 1))
                if op[0] == "store" and machine == "写缓冲":
                    steps.append((now, tuple(buffers[j] + ((op[1], op[2]),) if j == k else buffers[j] for j in (0, 1)), memory, regs))
                elif op[0] == "store":
                    steps.append((now, buffers, tuple(sorted({**dict(memory), op[1]: op[2]}.items())), regs))
                elif op[0] == "load":
                    value = {**dict(memory), **dict(buffers[k])}[op[1]]     # 自己缓冲里有更新的，就用它
                    steps.append((now, buffers, memory, tuple(sorted({**dict(regs), op[2]: value}.items()))))
                else:
                    steps.append((now, buffers, memory, regs))
        if not steps:
            results.add((dict(regs)["r1"], dict(regs)["r2"]))
        for s in steps:
            if s not in seen:
                seen.add(s)
                todo.append(s)
    return results


def main():
    for name, left, right, odd in TESTS:
        print(f"{name}\n    核 0：{'；'.join(left)}      核 1：{'；'.join(right)}")
        cells = [f"{m}：{'会' if odd in outcomes((left, right), m) else '不会'}" for m in ("顺序", "写缓冲", "宽松")]
        print(f"    会不会得到 r1 = {odd[0]}、r2 = {odd[1]}？   " + "   ".join(cells))


if __name__ == "__main__":
    main()

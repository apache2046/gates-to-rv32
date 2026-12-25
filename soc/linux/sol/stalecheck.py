"""练习 stalecheck 的参考答案。"""


def find_stale(steps):
    fresh = set()               # 上一次 fence.i 之后写过的字节的地址
    found = []
    for k, step in enumerate(steps):
        size = 4 if step.insn & 3 == 3 else 2
        if any(step.pc + i in fresh for i in range(size)):
            found.append(k)
        # 先查这条指令自己，再记它写了哪里：它取到的是写之前的内容
        if step.store:
            at, count = step.store
            fresh.update(range(at, at + count))
        # fence.i：从这里往后，取指看得见以前写的一切
        if step.insn == 0x0000100F:
            fresh.clear()
    return found

"""参考答案：按相关链的长短贪心地排。每个周期从“现在就能走”的指令里挑后面拖着的链最长的，再给它找一个能配对的同伴。"""


def depends(a, b) -> bool:
    """a 在前、b 在后。它们的先后换不得，就返回 True。"""
    return bool(a.writes and a.writes in b.reads           # b 要用 a 的结果
                or b.writes and b.writes in a.reads        # a 还要读 b 即将改掉的旧值
                or a.writes and a.writes == b.writes       # 两条写同一个寄存器，最后留下的得是 b
                or a.store and (b.load or b.store)         # 可能是同一个地址：有一条是写，就不换
                or b.store and a.load)


def wait(a, b) -> int:
    """b 至少要比 a 晚几个周期走。只有真的要用结果才要等；另外几种相关，同一个周期里排在后面就行。"""
    if a.writes and a.writes in b.reads:
        return 2 if a.late else 1
    return 0


def pairable(a, b) -> bool:
    same_port = (a.load or a.store) and (b.load or b.store) or a.mul and b.mul
    return not (same_port or a.writes and a.writes in b.reads)


def schedule(block, branch):
    n = len(block)
    # before[j]：必须排在第 j 条前面的那几条
    before = [[i for i in range(j) if depends(block[i], block[j])] for j in range(n)]
    # 从第 i 条到循环末尾，最长的一条链要几个周期。分支也算在内：它要的那个值，也得早点算出来
    height = [0] * n
    for i in reversed(range(n)):
        after = [j for j in range(i + 1, n) if i in before[j]]
        chains = [wait(block[i], block[j]) + height[j] for j in after]
        height[i] = max([wait(block[i], branch)] + chains)
    when: dict[int, int] = {}                              # 第几条 → 哪个周期走
    out, cycle = [], 0

    def can_go(j):                                         # 要等的都走了，结果也来得及
        return all(i in when and when[i] + wait(block[i], block[j]) <= cycle
                   for i in before[j])
    while len(out) < n:
        pair = []
        while len(pair) < 2:
            ready = [j for j in range(n) if j not in when and can_go(j)
                     and all(pairable(block[i], block[j]) for i in pair)]
            if not ready:
                break
            j = max(ready, key=lambda j: (height[j], -j))
            when[j] = cycle
            pair.append(j)
        out += pair
        cycle += 1
    return [block[j] for j in out]

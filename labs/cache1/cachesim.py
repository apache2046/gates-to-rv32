#!/usr/bin/env python3
"""cache 模拟器：把一串地址喂给一个 cache，数它 miss 了几次。不关心数据，也不关心时间，只回答“在不在”。

    python3 cachesim.py build/sort.trace --kind d --size 1K --line 16 --ways 1
    python3 cachesim.py build/sort.trace --kind i --size 1K,2K,4K --ways 1,2,4      逗号隔开的每种都算一遍
    python3 cachesim.py build/list.trace --kind d --size 4K --three                 把 miss 分成三种
    python3 cachesim.py build/dhrystone.trace --kind i --three --shift 0,2,4,6      把整个程序往后挪几个字节再数

轨迹文件由 trace 写出（见 trace.cpp）。--kind i 只看取指，d 只看读写，id 两样混在一起。
"""
import argparse


def load(path, kinds):
    """读一份地址轨迹，返回（选中的那些地址，指令条数）"""
    want = {"i": "i", "d": "rw", "id": "irw"}[kinds]
    trace, instructions = [], 0
    with open(path) as f:
        for text in f:
            if text[0] == "i":
                instructions += 1
            if text[0] in want:
                trace.append(int(text[2:10], 16))
    return trace, instructions


# 第一步：直接映射。每行一个格子，只记住里面是谁
def direct(trace, size, line):
    lines = size // line
    tags = [None] * lines                       # 每个格子里那一行的 tag，None 是空的
    miss = 0
    for addr in trace:
        block = addr // line                    # 去掉行内的 offset，剩下“第几行”
        index = block % lines                   # 它只能放在这一格
        tag = block // lines                    # 同一格的几行，靠它区分
        if tags[index] != tag:
            miss += 1
            tags[index] = tag                   # 换进来，原来的就没了
    return miss


# 第二步：组相联。每组几个格子，换掉最久没用的（LRU）。ways = 1 就是上面那个
def misses(trace, size, line, ways=1):
    sets = size // line // ways
    cache = [[] for _ in range(sets)]           # 每组一个列表，最近用过的排在最后
    miss = 0
    for addr in trace:
        block = addr // line
        group = cache[block % sets]
        tag = block // sets
        if tag in group:
            group.remove(tag)                   # 命中：拿出来，下面放回最后
        else:
            miss += 1
            if len(group) == ways:
                del group[0]                    # 满了：扔掉排在最前面的
        group.append(tag)
    return miss


# 第三步：给每次 miss 找原因。拿一个同样大、但随便放哪里都行的 cache 做参照
def three(trace, size, line, ways):
    sets, capacity = size // line // ways, size // line
    cache = [[] for _ in range(sets)]
    seen = set()                                # 曾经取进来过的行
    full = {}                                   # 参照的全相联 cache：键是行号，次序就是用过的先后
    cold = room = clash = 0
    for addr in trace:
        block = addr // line
        group, tag = cache[block % sets], block // sets
        in_full = block in full
        if tag in group:
            group.remove(tag)
        else:
            if block not in seen:
                cold += 1                       # 第一次碰到，再大的 cache 也躲不掉
            elif not in_full:
                room += 1                       # 参照的那个也没有：容量不够
            else:
                clash += 1                      # 参照的那个有：是位置撞在了一起
            if len(group) == ways:
                del group[0]
        group.append(tag)
        seen.add(block)
        full.pop(block, None)                   # 参照 cache 用同样的 LRU：先拿出来再放到最后
        full[block] = True
        if len(full) > capacity:
            del full[next(iter(full))]
    return cold, room, clash


def size_of(text):
    return int(text[:-1]) * 1024 if text[-1] in "Kk" else int(text)


def report(trace, n, size, line, ways, shift, why):
    shape = f"{size:>6} 字节，每行 {line:>3}，{ways} 路" + (f"，挪 {shift:>2} 字节" if shift else "")
    if why:
        cold, room, clash = three(trace, size, line, ways)
        m = cold + room + clash
        print(f"{shape}：miss {m:>7}  冷 {cold:>6}  容量 {room:>7}  冲突 {clash:>7}")
    else:
        m = misses(trace, size, line, ways)
        print(f"{shape}：miss {m:>7}  占 {100 * m / len(trace):6.2f}%  每千条指令 {1000 * m / n:7.2f}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("trace")
    ap.add_argument("--kind", default="d", choices=["i", "d", "id"])
    ap.add_argument("--size", default="1K", help="总容量，不算 tag，例如 512 或 4K；逗号隔开可以给几个")
    ap.add_argument("--line", default="16", help="一行几个字节")
    ap.add_argument("--ways", default="1", help="每组几行；1 是直接映射")
    ap.add_argument("--three", action="store_true", help="把 miss 分成三种")
    ap.add_argument("--shift", default="0", help="每个地址都加上这么多字节，好像程序整个往后挪了；逗号隔开可以给几个")
    a = ap.parse_args()
    trace, n = load(a.trace, a.kind)
    print(f"{a.trace}：{n} 条指令，{len(trace)} 次访问")
    for size in map(size_of, a.size.split(",")):
        for line in map(int, a.line.split(",")):
            for ways in map(int, a.ways.split(",")):
                for shift in map(int, a.shift.split(",")):
                    report([x + shift for x in trace] if shift else trace, n, size, line, ways, shift, a.three)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""会写的 cache 模拟器：同一串读写，比较写穿和写回各在总线上搬了多少东西。

    python3 writesim.py build/copy.trace --size 1K --line 16 --ways 1

轨迹文件由上一章的 trace 写出：`r 80000a10 4` 是读，`w 80000a14 4` 是写。
写穿：每次写都直接写进内存，cache 里有这一行就顺手改掉；没有就不取（no-write-allocate）。
写回：只写 cache，把这一行标成 dirty，等它被换掉的时候再整行写进内存；写 miss 也先把整行取进来（write-allocate）。
"""
import argparse


def load(path):
    """读一份轨迹，只留读写：[(是不是写, 地址)]；另外返回指令条数"""
    ops, instructions = [], 0
    with open(path) as f:
        for text in f:
            if text[0] == "i":
                instructions += 1
            else:
                ops.append((text[0] == "w", int(text[2:10], 16)))
    return ops, instructions


def simulate(ops, size, line, ways, back):
    """back=True 写回，False 写穿。返回一份计数"""
    sets = size // line // ways
    cache = [[] for _ in range(sets)]           # 每组一个列表，每项是 [tag, dirty]，最近用过的排在最后
    count = {"读 miss": 0, "写 miss": 0, "取进来的行": 0, "写回去的行": 0, "直接写内存": 0}
    for write, addr in ops:
        block = addr // line
        group, tag = cache[block % sets], block // sets
        here = next((entry for entry in group if entry[0] == tag), None)
        if here is None:
            count["写 miss" if write else "读 miss"] += 1
            if write and not back:              # 写穿、不分配：直接写内存，cache 里什么都不动
                count["直接写内存"] += 1
                continue
            if len(group) == ways:
                gone = group.pop(0)             # 换掉最久没用的
                count["写回去的行"] += gone[1]  # 它是 dirty 的，内存里那份是旧的，得先写回去
            here = [tag, False]
            count["取进来的行"] += 1
        else:
            group.remove(here)
        group.append(here)
        if write:
            if back:
                here[1] = True                  # 只改了 cache，内存还是旧的
            else:
                count["直接写内存"] += 1
    count["最后还没写回的行"] = sum(entry[1] for group in cache for entry in group)
    return count


def bus(count, line):
    """（总线上一共几次请求，一共搬几个字）。最后还留在 cache 里的 dirty 行，迟早也要写回去，算进来"""
    lines = count["取进来的行"] + count["写回去的行"] + count["最后还没写回的行"]
    return lines + count["直接写内存"], lines * (line // 4) + count["直接写内存"]


def size_of(text):
    return int(text[:-1]) * 1024 if text[-1] in "Kk" else int(text)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("trace")
    ap.add_argument("--size", default="1K")
    ap.add_argument("--line", type=int, default=16)
    ap.add_argument("--ways", type=int, default=1)
    a = ap.parse_args()
    ops, n = load(a.trace)
    writes = sum(w for w, _ in ops)
    print(f"{a.trace}：{n} 条指令，读 {len(ops) - writes} 次，写 {writes} 次")
    for name, back in (("写穿", False), ("写回", True)):
        c = simulate(ops, size_of(a.size), a.line, a.ways, back)
        requests, words = bus(c, a.line)
        print(f"  {name}：读 miss {c['读 miss']:>6}，写 miss {c['写 miss']:>6}；"
              f"取 {c['取进来的行']:>6} 行，写回 {c['写回去的行'] + c['最后还没写回的行']:>6} 行，直接写 {c['直接写内存']:>6} 个字；"
              f"总线请求 {requests:>6} 次，搬 {words:>6} 个字")


if __name__ == "__main__":
    main()

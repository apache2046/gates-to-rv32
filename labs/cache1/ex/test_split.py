"""检查练习 split：用另一种办法（把地址写成二进制再切开）算标准答案，随机比 5000 组。"""
import importlib.util
import random
import sys


def load(path):
    spec = importlib.util.spec_from_file_location("mine", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def standard(addr, size, line, ways):
    """标准答案：32 位二进制的字符串，从右往左切。line、组数是 2 的幂，它们的二进制里 1 后面有几个 0，就切几位"""
    text = f"{addr:032b}"
    low = bin(line).count("0") - 1
    mid = bin(size // line // ways).count("0") - 1
    offset = text[32 - low:]
    index = text[32 - low - mid:32 - low]
    tag = text[:32 - low - mid]
    return int(tag, 2), int(index or "0", 2), int(offset, 2)


CASES = [                                       # 讲过的几个，先查它们
    (0x8000_0214, 1024, 16, 1), (0x8000_0214, 1024, 16, 2), (0x8000_0214, 1024, 16, 64),
    (0x1234_5678, 4096, 64, 4), (0xFFFF_FFFC, 8192, 32, 1), (0x0000_0000, 256, 8, 2),
]


def main():
    mine = load(sys.argv[1]).split
    rng = random.Random(1)
    cases = list(CASES)
    for _ in range(5000):
        line = 1 << rng.randint(2, 7)
        ways = 1 << rng.randint(0, 3)
        size = line * ways << rng.randint(0, 9)
        cases.append((rng.randrange(1 << 32), size, line, ways))
    for addr, size, line, ways in cases:
        want = standard(addr, size, line, ways)
        got = tuple(mine(addr, size, line, ways))
        if got != want:
            print(f"FAIL  地址 {addr:#010x}，容量 {size}，每行 {line} 字节，{ways} 路：")
            print(f"      你的 tag={got[0]:#x} index={got[1]} offset={got[2]}")
            print(f"      应当 tag={want[0]:#x} index={want[1]} offset={want[2]}")
            return 1
    print(f"PASS  split：{len(cases)} 组地址和形状都对")
    return 0


if __name__ == "__main__":
    sys.exit(main())

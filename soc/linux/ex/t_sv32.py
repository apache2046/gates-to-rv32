#!/usr/bin/env python3
"""检查练习 sv32：先按一张“虚拟页 → 物理页”的表造出页表，再看查出来的是不是表里写的。    t_sv32.py ex|sol"""
import importlib.util
import random
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("sv32", Path(sys.argv[1]) / "sv32.py")
sv32 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sv32)
V, R, W, X, U, G, A, D = (1 << k for k in range(8))
mem: dict[int, int] = {}
ROOT, reads = 0x80123, 0


def read(pa: int) -> int:
    global reads
    reads += 1
    if pa % 4 or not 0 <= pa < 1 << 34:
        raise AssertionError(f"read({pa:#x})：不是一个字的物理地址")
    return mem.get(pa, 0)


tables: dict[int, int] = {}                       # 第一级的下标 → 第二级页表在哪一页


def small(va: int, ppn: int, flags: int) -> None:
    top = va >> 22
    if top not in tables:
        tables[top] = 0x90000 + len(tables)
        mem[ROOT * 4096 + 4 * top] = tables[top] << 10 | V
    mem[tables[top] * 4096 + 4 * (va >> 12 & 0x3FF)] = ppn << 10 | flags


def big(va: int, ppn: int, flags: int) -> None:
    mem[ROOT * 4096 + 4 * (va >> 22)] = ppn << 10 | flags


FULL = V | R | W | X | A | D
small(0x00010000, 0x80200, V | R | X | U | A)             # 用户的代码
small(0x00011000, 0x80377, V | R | W | U | A | D)         # 用户的数据
small(0x00012000, 0x3FFFFF, V | R | U | A)                # 物理地址超过 32 位
small(0x00013000, 0x80400, V | R | W | U | A)             # 还没有写过：D = 0
small(0x00014000, 0x80401, V | R | W | U | D)             # 还没有用过：A = 0
small(0x00015000, 0x80402, R | W | U | A | D)             # V = 0
small(0x00016000, 0x80403, V | W | U | A | D)             # W = 1 而 R = 0
small(0x00017000, 0x80404, V | X | U | A)                 # 只能执行
small(0x00018000, 0x80405, V | A | D)                     # 第二级还是“指向下一级”
small(0xC0000000, 0x80000, FULL)                          # 内核自己的页
big(0x40000000, 0x80400, FULL | U)                        # 4 MiB 的大页
big(0x40400000, 0x80401, FULL | U)                        # 大页，没有对齐
small(0x0001A000, 0x80406, V | W | X | U | A | D)         # 能写、能执行，却不能读：也是保留的组合
mem[ROOT * 4096 + 4 * (0x00800000 >> 22)] = tables[0] << 10 | V | W     # 第一级：指着一张好好的二级页表，可是 W = 1
FAULT = None
CASES = [
    ("用户取指，4 KiB 的页", 0x00010ABC, "x", True, 0x80200ABC), ("用户读代码页", 0x00010004, "r", True, 0x80200004),
    ("用户写代码页", 0x00010004, "w", True, FAULT), ("用户写数据页", 0x00011FFC, "w", True, 0x80377FFC),
    ("用户执行数据页", 0x00011000, "x", True, FAULT), ("物理地址有 34 位", 0x00012010, "r", True, 0x3FFFFF010),
    ("D = 0，读", 0x00013000, "r", True, 0x80400000), ("D = 0，写", 0x00013000, "w", True, FAULT), ("A = 0", 0x00014000, "r", True, FAULT),
    ("V = 0", 0x00015000, "r", True, FAULT), ("保留的组合 W 而不 R", 0x00016000, "w", True, FAULT),
    ("保留的组合 W 和 X，没有 R", 0x0001A000, "x", True, FAULT), ("第一级就是保留的组合", 0x00810ABC, "x", True, FAULT),
    ("只能执行的页：取指", 0x00017008, "x", True, 0x80404008), ("只能执行的页：读", 0x00017008, "r", True, FAULT),
    ("第二级还不是叶子", 0x00018000, "r", True, FAULT), ("第一级就没有", 0x7FC00000, "r", True, FAULT), ("第二级没有", 0x00019000, "r", True, FAULT),
    ("内核读自己的页", 0xC0000123 & ~3, "r", False, 0x80000120), ("用户碰内核的页", 0xC0000120, "r", True, FAULT), ("内核碰用户的页", 0x00011000, "r", False, FAULT),
    ("4 MiB 的大页", 0x40123454, "r", True, 0x80523454), ("大页没有对齐", 0x40400000, "r", True, FAULT),
]
bad = 0


def ask(va: int, access: str, user: bool):
    try:
        return sv32.translate(read, ROOT, va, access, user)
    except sv32.PageFault:
        return FAULT


def text(pa) -> str:
    return "PageFault" if pa is None else f"{pa:#x}" if isinstance(pa, int) else repr(pa)


for name, va, access, user, want in CASES:
    got = ask(va, access, user)
    bad += got != want
    if got != want:
        print(f"FAIL  {name}：translate(…, {va:#010x}, {access!r}, user={user}) 应当是 {text(want)}，得到 {text(got)}")
rng, plan = random.Random(32), {}
for _ in range(3000):                                     # 再随机造 3000 个页，每页查两次
    vpn, ppn, flags = rng.randrange(0x80000, 0xBFFFF), rng.randrange(1 << 22), V | A | rng.choice([R, X, R | X, R | W, R | W | X]) | rng.choice([0, U]) | rng.choice([0, D])
    small(vpn << 12, ppn, flags)
    plan[vpn] = ppn, flags
wrong = 0
for vpn, (ppn, flags) in plan.items():
    for _ in range(2):
        off, access, user = rng.randrange(1024) * 4, rng.choice("rwx"), rng.random() < 0.5
        allowed = bool(flags & U) == user and flags & {"r": R, "w": W, "x": X}[access] and (access != "w" or flags & D)
        wrong += ask(vpn << 12 | off, access, user) != (ppn << 12 | off if allowed else FAULT)
print(f"{len(CASES)} 种情形，{len(CASES) - bad} 种对；随机造的 {len(plan)} 个页，查 {2 * len(plan)} 次，错 {wrong} 次")
if bad or wrong:
    print("FAIL  sv32")
    sys.exit(1)
print("PASS  sv32")

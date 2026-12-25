#!/usr/bin/env python3
"""给 Linux 6.1.14（没有 MMU 的 RV32 版本）补上一条漏掉的 fence.i。

    python3 linux_fix.py linux.bin            直接改这个文件（tools/setup_linux.py --flat 做出来的，或者内核的 Image）
    python3 linux_fix.py linux.bin --check    只看补过没有

内核给进程送信号时，要让处理函数返回到两条指令：li a7, 139（rt_sigreturn）和 ecall。有 MMU 的内核把它们放在 vdso 里；
没有 MMU 的内核在用户栈上现写这两条，再让 ra 指向它们。6.1.14 写完以后没有执行 fence.i：
指令和数据不分开缓存的处理器（以及所有不模拟 cache 的模拟器）看不出问题；core_sys 的 D-cache 是写回的，
新写的两条还在 D-cache 里，取指从存储器拿到的是栈上的旧内容，进程就跑飞了。

上游的修正是 2023-04-11 的提交 8d736482749f “riscv: add icache flush for nommu sigreturn trampoline”：
拷贝之后加一句 flush_icache_range。6.1.14 没有它，6.1.25 有。我们没有重新编译内核，于是直接改机器码，做同一件事：
拷贝函数返回后的第一条指令换成一条跳转，跳到映像头里保留不用的 12 个字节，在那里补上 fence.i 再跳回来。
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

BASE = 0x8000_0000
AFTER = 0x8000_2B4C                     # 拷贝函数返回后的第一条指令（在 do_notify_resume 里，编译器把 setup_rt_frame 并了进来）
STUB = 0x8000_0024                      # 映像头的 res1、res2：规定保留，都是 0
FENCE_I = 0x0000_100F
# 改之前先核对周围的机器码：不是这一版内核就不动手
EXPECT = {
    0x8000_2B40: 0x2105_8593,           # addi a1, a1, 528      a1 = 那两条指令的地址
    0x8000_2B48: 0xA180_80E7,           # jalr ra, -1512(ra)    拷贝 8 个字节
    AFTER: 0xF984_2783,                 # lw   a5, -104(s0)
    STUB: 0, STUB + 4: 0, STUB + 8: 0,
    0x802E_3210: 0x08B0_0893,           # addi a7, zero, 139
    0x802E_3214: 0x0000_0073,           # ecall
}


def jump(at: int, to: int) -> int:
    """jal x0, to"""
    v = (to - at) & 0xFFFF_FFFF
    return (v >> 20 & 1) << 31 | (v >> 1 & 0x3FF) << 21 | (v >> 11 & 1) << 20 | (v >> 12 & 0xFF) << 12 | 0x6F


def word(data: bytearray, at: int) -> int:
    return struct.unpack_from("<I", data, at - BASE)[0]


def fixed(data: bytearray) -> bool:
    return word(data, AFTER) == jump(AFTER, STUB) and word(data, STUB + 4) == FENCE_I


def fix(data: bytearray) -> None:
    for at, want in EXPECT.items():
        if word(data, at) != want:
            raise SystemExit(f"{at:#x} 处是 {word(data, at):08x}，应为 {want:08x}：这不是 6.1.14 的那份内核，没有改动它")
    moved = word(data, AFTER)
    for at, v in ((STUB, moved), (STUB + 4, FENCE_I), (STUB + 8, jump(STUB + 8, AFTER + 4)), (AFTER, jump(AFTER, STUB))):
        struct.pack_into("<I", data, at - BASE, v)


def main() -> int:
    names = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(names) != 1:
        print(__doc__)
        return 2
    path = Path(names[0])
    data = bytearray(path.read_bytes())
    if "--check" in sys.argv:
        print("已经补过" if fixed(data) else "没有补过")
        return 0
    if fixed(data):
        print(f"{path}：已经补过，不用再改")
        return 0
    fix(data)
    path.write_bytes(data)
    print(f"{path}：补上了 fence.i（{AFTER:#x} 跳到 {STUB:#x}，再跳回来）")
    return 0


if __name__ == "__main__":
    sys.exit(main())

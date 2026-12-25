# 64 位加法：高、低 32 位各占一个寄存器。没有进位标志，进位靠一次比较求出来
        li    a0, 0xFFFFFFFF   # x 的低 32 位
        li    a1, 1            # x 的高 32 位        x = 0x1_FFFFFFFF
        li    a2, 2            # y 的低 32 位
        li    a3, 0            # y 的高 32 位        y = 0x0_00000002
        add   a0, a0, a2       # 低位相加
        sltu  t0, a0, a2       # 和比加数还小，说明绕过了 2^32：t0 就是进位
        add   a1, a1, a3       # 高位相加
        add   a1, a1, t0       # 再加上进位
        ebreak

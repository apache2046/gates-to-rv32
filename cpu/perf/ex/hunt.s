# 练习 hunt：写一个循环，让慢核比正常的核至少多用四分之一的周期。
# 只改 loop 和 bnez 之间的几条，最多 6 条；a0 指向一块对齐好的 64 字节存储器，t0 – t6 随便用。
# 两颗核的 D-cache miss 次数必须相同，正常的核跑它不许超过 CPI 1.3：别的毛病都不要混进来。
    .globl main
main:
    la    a0, block
    li    a2, 200                    # 转 200 圈
    li    t0, 1
    slti  x0, x0, 1                  # 从这里开始计数
loop:
    lw    t1, 0(a0)                  # ← 改这几条
    lw    t2, 4(a0)
    add   t3, t0, t0
    addi  a2, a2, -1
    bnez  a2, loop
    slti  x0, x0, 2                  # 到这里为止
    li    a0, 0
    ret

    .bss
    .balign 64
block:
    .zero 64

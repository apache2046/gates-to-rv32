# 练习 hunt 的参考答案：store 后面紧跟着 load，读的是同一行里的*另一个*字。
    .globl main
main:
    la    a0, block
    li    a2, 200                    # 转 200 圈
    li    t0, 1
    slti  x0, x0, 1                  # 从这里开始计数
loop:
    sw    t0, 0(a0)
    lw    t1, 4(a0)                  # 同一行，不同的字：正常的核不用等
    sw    t0, 8(a0)
    lw    t2, 12(a0)
    addi  a2, a2, -1
    bnez  a2, loop
    slti  x0, x0, 2                  # 到这里为止
    li    a0, 0
    ret

    .bss
    .balign 64
block:
    .zero 64

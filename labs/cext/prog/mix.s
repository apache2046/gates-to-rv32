# 长短指令混着排，四种位置都有。c. 开头的是 16 位，其余是 32 位
    li   a0, 1
    li   s0, 3
    .balign 4
again:
    c.addi a0, 1               # ① 字的低半
    c.mv   a1, a0              # ② 字的高半
    lui    a2, 0x12345         # ③ 正好占满一个字
    c.addi a1, 2               # ① 低半
    xor    a3, a2, a1          # ④ 横跨两个字：前一半在高半，后一半在下一个字里
    add    a4, a3, a0          # ④ 又是一条
    c.addi s0, -1              # ② 高半
    c.bnez s0, again
    li   t0, 0x5555
    li   t1, 0x100000
    sw   t0, 0(t1)
stop:
    j    stop

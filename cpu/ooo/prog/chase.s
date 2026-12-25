# p = p->next：下一次的地址，就是这一次取回来的数。每一步都 miss，每一步都要等上一步
        li    a1, 0x4000
        li    a0, 48
        li    s0, 0
        mv    t2, a1           # 先把链表搭好：每个结点在上一个后面 1236 字节处（在 16 KiB 里转圈）
        li    t3, 0
        li    t4, 0x3ffc
build:  addi  t3, t3, 1236
        and   t3, t3, t4
        add   t5, a1, t3
        sw    t5, 0(t2)
        mv    t2, t5
        addi  a0, a0, -1
        bnez  a0, build
        li    a0, 48
        .balign 8
loop:   lw    a1, 0(a1)        # 要等它回来，才知道下一个在哪里
        addi  s0, s0, 1
        addi  a0, a0, -1
        bnez  a0, loop
        ebreak

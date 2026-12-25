# 走一遍链表，把每个节点里的数加起来：3 + 1 + 4 + 1 + 5 = 14
        la    a0, n0
        li    a1, 0
next:   lw    a2, 0(a0)        # 节点里的数
        add   a1, a1, a2
        lw    a0, 4(a0)        # 下一个节点的地址
        bnez  a0, next         # 是 0 就到头了
        ebreak

        .data
n0:     .word 3, n1            # 每个节点两个字：一个数，下一个节点的地址
n1:     .word 1, n2
n2:     .word 4, n3
n3:     .word 1, n4
n4:     .word 5, 0

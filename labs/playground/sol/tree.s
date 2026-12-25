# 练习 9　二叉树求和。每个节点三个字：值、左孩子的地址、右孩子的地址
# 没有孩子就是 0。用递归把所有节点的值加起来，放进 a0
        li    sp, 0x10000
        la    a0, root
        lw    a0, 0(a0)        # a0：根节点的地址，空树就是 0
        call  sum
        ebreak

sum:    beqz  a0, 1f           # 空树的和是 0，a0 已经是 0 了
        addi  sp, sp, -16
        sw    ra, 12(sp)
        sw    s0, 8(sp)
        sw    s1, 4(sp)
        mv    s0, a0           # s0：这个节点，两次调用之后还要用
        lw    a0, 4(s0)
        call  sum              # 左边的和
        mv    s1, a0
        lw    a0, 8(s0)
        call  sum              # 右边的和
        lw    t0, 0(s0)
        add   a0, a0, s1
        add   a0, a0, t0       # 左 + 右 + 自己
        lw    s1, 4(sp)
        lw    s0, 8(sp)
        lw    ra, 12(sp)
        addi  sp, sp, 16
1:      ret

        .data
root:   .word n1
n1:     .word 5, n2, n3
n2:     .word 3, 0, n4
n3:     .word 8, n5, 0
n4:     .word 4, 0, 0
n5:     .word 1, 0, 0

# 练习 9　二叉树求和。每个节点三个字：值、左孩子的地址、右孩子的地址
# 没有孩子就是 0。用递归把所有节点的值加起来，放进 a0
        li    sp, 0x10000
        la    a0, root
        lw    a0, 0(a0)        # a0：根节点的地址，空树就是 0
        call  sum
        ebreak

sum:    # a0 是节点的地址，结果也放在 a0。从这里往下写

        ret

        .data
root:   .word n1
n1:     .word 5, n2, n3
n2:     .word 3, 0, n4
n3:     .word 8, n5, 0
n4:     .word 4, 0, 0
n5:     .word 1, 0, 0

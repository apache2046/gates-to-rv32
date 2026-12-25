# 慢的在前，出错的在后：异常要等前面的都提交了才引发
        la    t0, handler
        csrw  mtvec, t0
        la    s0, v
        li    a0, 1000
        li    a1, 7
        li    a3, 0
        div   a2, a0, a1       # 34 个周期
        lw    t1, 1(s0)        # 地址没有对齐：早就知道要出错，可是还没轮到它
        addi  a3, a3, 1        # 早就算完了，可是不算数
        ebreak

        .balign 4
handler:
        mv    a4, a2           # 除法已经做完了
        mv    a5, a3           # 出错的那条后面的，一条也没有做
        csrr  t2, mepc
        ebreak

        .data
v:      .word 11, 22

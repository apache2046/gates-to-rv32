# 两条指令都写 t0。老的那条提交了，新的那条算完了、还没有提交，这时又来了一条要读 t0 的
        la    s0, v
        li    a1, 100
        li    a2, 7
        lw    t0, 0(s0)        # 老的：t0 = 1，很快就提交
        div   a3, a1, a2       # 很慢，把后面的提交都挡住
        li    t0, 2            # 新的：早就算完了，被除法挡着，提交不了
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        add   a0, t0, zero     # 派遣的时候，老的已经提交，新的还没有。要的是 2
        ebreak

        .data
v:      .word 1

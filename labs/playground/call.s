# 函数里再调用函数：far(a0, a1) = |a0| + |a1|
        li    sp, 0x10000      # 栈从 RAM 的最高处往下长
        li    a0, -30
        li    a1, 12
        call  far
        ebreak

far:    addi  sp, sp, -16      # 在栈上借 16 个字节
        sw    ra, 12(sp)       # 马上要再调用别人，ra 会被改掉，先存好
        sw    s0, 8(sp)        # 要用 s0，按约定先存旧值
        mv    s0, a1           # 第二个参数挪到 s0：调用回来它还在
        call  abs              # a0 = |a0|
        sw    a0, 4(sp)        # 第一个结果先放在栈上
        mv    a0, s0
        call  abs
        lw    t0, 4(sp)
        add   a0, a0, t0
        lw    s0, 8(sp)        # 按相反的次序还原
        lw    ra, 12(sp)
        addi  sp, sp, 16       # 借多少还多少
        ret

abs:    bgez  a0, 1f           # 它不调用别人，不用碰栈
        neg   a0, a0
1:      ret

# 常数夹在代码里：无条件跳转的后面放着一个数据字，它永远不该被当成指令执行
        la    t0, handler
        csrw  mtvec, t0
        li    a0, 7
        j     over                 # 跳过下面的常数
        .word 0xFFFFFFFF           # 数据，不是指令。可是流水线已经把它取进来了
over:   addi  a0, a0, 1            # a0 = 8
        ebreak

handler:
        li    a0, -1               # 走到这里就错了：这个程序里没有异常
        ebreak

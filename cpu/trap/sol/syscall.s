# 练习 syscall 的一种解法
        la    t0, handler
        csrw  mtvec, t0
        li    t0, 7                # t0 在主程序里还要用，handler 不能弄坏它
        li    a0, 30
        li    a1, 19
        li    a7, 1
        ecall                      # a0 = 30 + 19 = 49
        mv    a1, t0
        li    a7, 2
        ecall                      # a0 = 49 - 7 = 42
        ebreak

handler:
        csrw  mscratch, t0         # 把 t0 寄存在 mscratch 里，腾出一个寄存器来用
        li    t0, 1
        beq   a7, t0, do_add
        li    t0, 2
        beq   a7, t0, do_sub
        li    a0, -1               # 没有这种服务
        j     done
do_add: add   a0, a0, a1
        j     done
do_sub: sub   a0, a0, a1
done:   csrr  t0, mepc
        addi  t0, t0, 4            # 回到 ecall 的下一条
        csrw  mepc, t0
        csrr  t0, mscratch         # 把 t0 取回来
        mret

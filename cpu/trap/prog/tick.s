# 一个像样的中断 handler：用到的寄存器先存到栈上，看清原因再动手，做完原样取回来。
# 主程序累加一个数组，全程不知道自己被打断过：结果总是 5050
        .equ  MTIME,    0x0200BFF8
        .equ  MTIMECMP, 0x02004000
        .equ  PERIOD,   200

        la    sp, stack_top
        la    t0, handler
        csrw  mtvec, t0
        li    t0, MTIME
        lw    t1, 0(t0)
        addi  t1, t1, PERIOD
        li    t0, MTIMECMP
        sw    zero, 4(t0)
        sw    t1, 0(t0)            # 约第一次
        li    t0, 0x80
        csrw  mie, t0
        csrsi mstatus, 8

        li    a0, 0                # 主程序：1 + 2 + … + 100
        li    t0, 100
sum:
            add   a0, a0, t0
            addi  t0, t0, -1
            bnez  t0, sum
        ebreak

handler:
save:                              # ① 保存现场：handler 里要用到的寄存器，一个不能漏
        addi  sp, sp, -16
        sw    t0, 0(sp)
        sw    t1, 4(sp)
which:                             # ② 看清是谁
        csrr  t0, mcause
        bgez  t0, unexpected       # 最高位是 0：不是中断
        slli  t0, t0, 1            # 挤掉最高位
        addi  t0, t0, -14          # 7 × 2
        bnez  t0, unexpected       # 不是定时器
work:                              # ③ 干活：约下一次（同时撤掉这一次的请求），计数加一
        li    t0, MTIMECMP
        lw    t1, 0(t0)
        addi  t1, t1, PERIOD
        sw    t1, 0(t0)
        la    t0, ticks
        lw    t1, 0(t0)
        addi  t1, t1, 1
        sw    t1, 0(t0)
restore:                           # ④ 恢复现场，次序和保存时相反
        lw    t1, 4(sp)
        lw    t0, 0(sp)
        addi  sp, sp, 16
        mret                       # ⑤ 返回
unexpected:
        ebreak

        .data
ticks:  .word 0
        .zero 60                   # 栈：从 stack_top 往低地址长
stack_top:

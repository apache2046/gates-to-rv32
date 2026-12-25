# 除法刚开始算，定时器响了：处理器什么时候理它？
    la   t0, handler
    csrw mtvec, t0
    li   a0, -1                # 被除数 32 位都用上了，这条除法要在 X 段待 34 个周期
    li   a1, 3
    li   s0, 0x02004000        # mtimecmp：mtime 走到这个数，定时器中断就举起来
    li   s1, 0x0200bff8        # mtime：每个周期加 1
    li   s2, -1
    li   s3, 2                 # 走两圈，看第二圈
    sw   s2, 4(s0)             # 高半先放最大，暂时不会响
    li   t0, 0x80
    csrw mie, t0               # 允许定时器中断
    csrsi mstatus, 8           # 总开关
again:
    lw   t1, 0(s1)
    addi t1, t1, 24            # 从读到时间算起，24 个周期以后响
    sw   t1, 0(s0)
    sw   zero, 4(s0)
divide:
    divu a2, a0, a1
    add  a3, a2, a0
    addi s3, s3, -1
    bnez s3, again
    li   t0, 0x5555
    li   t1, 0x100000
    sw   t0, 0(t1)
stop:
    j    stop
    .align 2
handler:
    csrr t2, mcause            # 先看是谁
    sw   s2, 4(s0)             # 撤掉请求
    mret

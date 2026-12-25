# 用一个程序抓住四个错误：参考答案
    li   s11, 2
begin:
    li   a0, -5
    li   a1, 1000
    li   a2, 7
    la   s0, cell

    # 错误 1：a0 的高半是负的，1000 的高半是 0，两个交叉的部分积加起来是负数
    mulh a4, a0, a1

    mul  a5, a2, a1            # 错误 2：紧挨着用乘积
    add  a6, a5, a2

    # 错误 3：add 进 X 段的时候，这条 addi 正在 W 段，下个周期就走掉了；而 add 还得等
    # lw 一个周期，t2 必须在等的时候收下来。t2 每圈的值不同，拿到旧值才看得出来
    addi t2, s11, 50
    lw   t3, 0(s0)
    add  t4, t2, t3

    # 错误 4：一定成立的分支。处理器先沿着“不跳”的方向走，第一条除法已经开始算了才被 flush；
    # 马上又来一条，应当得 1。除法器没有停的话，拿到的是 1000 ÷ 7
    beqz zero, over
    divu t5, a1, a2
over:
    divu t6, a2, a2
end:
    addi s11, s11, -1
    bnez s11, begin
    li   t0, 0x5555
    li   t1, 0x100000
    sw   t0, 0(t1)
stop:
    j    stop
    .align 4
cell:
    .word 100

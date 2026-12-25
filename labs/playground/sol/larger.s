# 练习 2　x 和 y 都是有符号数，把大的那个放进 a0
        la    t0, x
        lw    a0, 0(t0)        # a0 = x
        lw    a1, 4(t0)        # a1 = y
        bge   a0, a1, done     # x 已经够大，a0 不用动
        mv    a0, a1
done:   ebreak

        .data
x:      .word 3
y:      .word 9

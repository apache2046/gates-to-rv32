# 斐波那契数列 0 1 1 2 3 5 8 … 的第 12 项，结果留在 a0（应为 144）
        li    t0, 12           # t0：还要往前走几步
        li    a0, 0            # a0 = f(0)
        li    a1, 1            # a1 = f(1)
loop:   beqz  t0, done         # 走完了
        add   t1, a0, a1       # t1 = 前两项之和
        mv    a0, a1
        mv    a1, t1
        addi  t0, t0, -1
        j     loop
done:   ebreak

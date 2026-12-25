# 练习 5　数出 x 的二进制里有几个 1，放进 a0
        la    t0, x
        lw    t0, 0(t0)        # t0 = x
        li    a0, 0
loop:   beqz  t0, done
        addi  t1, t0, -1       # 减 1：最低的那个 1 变成 0，下面全变 1
        and   t0, t0, t1       # 再与一下，正好去掉最低的 1
        addi  a0, a0, 1
        j     loop             # 有几个 1 就转几圈
done:   ebreak

        .data
x:      .word 0x12345678

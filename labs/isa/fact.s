# 递归：fact(3) = 3 × fact(2) = 3 × 2 × fact(1) = 6，结果留在 a0
# int fact(int n) { if (n <= 1) return 1;  return mul(fact(n - 1), n); }
main:   li    sp, 0x1000
        li    a0, 3
        jal   fact
        ebreak

fact:   addi  sp, sp, -16      # 借 16 个字节
        sw    ra, 12(sp)       # 下面还要调用别人，ra 会被改掉
        sw    s0, 8(sp)        # s0 是“用了就要还原”的寄存器，用之前先存
        mv    s0, a0           # n 在调用之后还要用，搬到 s0
        li    a0, 1            # 先当作 n <= 1：返回值是 1
        ble   s0, a0, back
        addi  a0, s0, -1
        jal   fact             # a0 = fact(n - 1)
        mv    a1, s0
        jal   mul              # a0 = a0 × n
back:   lw    s0, 8(sp)        # 还原 s0 和 ra
        lw    ra, 12(sp)
        addi  sp, sp, 16       # 把 16 个字节还回去
        ret

# mul(a, b) = a × b，用连加做。RV32I 没有乘法指令
mul:    mv    t0, a0
        li    a0, 0
more:   beqz  a1, done         # 还要加 a1 次
        add   a0, a0, t0
        addi  a1, a1, -1
        j     more
done:   ret

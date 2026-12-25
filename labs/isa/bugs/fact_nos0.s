# 递归：fact(3)，结果留在 a0
main:   li    sp, 0x1000
        li    a0, 3
        jal   fact
        ebreak

fact:   addi  sp, sp, -16
        sw    ra, 12(sp)
        mv    s0, a0
        li    a0, 1
        ble   s0, a0, back
        addi  a0, s0, -1
        jal   fact
        mv    a1, s0
        jal   mul
back:   lw    ra, 12(sp)
        addi  sp, sp, 16
        ret

mul:    mv    t0, a0
        li    a0, 0
more:   beqz  a1, done
        add   a0, a0, t0
        addi  a1, a1, -1
        j     more
done:   ret

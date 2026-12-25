# void map(int (*f)(int), int *v, int n)
map:    addi  sp, sp, -16
        sw    ra, 12(sp)
        mv    t0, a0
        mv    t1, a1
        mv    t2, a2
next:   beqz  t2, done
        lw    a0, 0(t1)
        jalr  t0
        sw    a0, 0(t1)
        addi  t1, t1, 4
        addi  t2, t2, -1
        j     next
done:   lw    ra, 12(sp)
        addi  sp, sp, 16
        ret

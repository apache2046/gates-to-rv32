# int max(int *v, int n)
max:    lw    t0, 0(a0)
        slli  t1, a1, 2
        add   t1, a0, t1
next:   addi  a0, a0, 4
        bgeu  a0, t1, done
        lw    t2, 0(a0)
        bgeu  t0, t2, next
        mv    t0, t2
        j     next
done:   mv    a0, t0
        ret

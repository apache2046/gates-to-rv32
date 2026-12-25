# int strlen(char *s)
strlen: mv    t0, a0
next:   lbu   t1, 0(t0)
        addi  t0, t0, 1
        bnez  t1, next
        sub   a0, t0, a0
        ret

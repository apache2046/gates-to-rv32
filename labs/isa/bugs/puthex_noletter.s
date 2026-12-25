# void puthex(unsigned x)
puthex: li    t0, 0x10000000
        li    t1, 8
digit:  srli  t2, a0, 28
        slli  a0, a0, 4
        addi  t2, t2, '0'
        sb    t2, 0(t0)
        addi  t1, t1, -1
        bnez  t1, digit
        ret

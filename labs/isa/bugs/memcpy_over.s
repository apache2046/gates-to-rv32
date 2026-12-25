# void *memcpy(void *dst, const void *src, unsigned n)
memcpy: add   t0, a0, a2
        mv    t1, a0
        or    t2, a0, a1
        andi  t2, t2, 3
        bnez  t2, tail
words:  bgeu  t1, t0, done
        lw    t2, 0(a1)
        sw    t2, 0(t1)
        addi  a1, a1, 4
        addi  t1, t1, 4
        j     words
tail:   bgeu  t1, t0, done
        lbu   t2, 0(a1)
        sb    t2, 0(t1)
        addi  a1, a1, 1
        addi  t1, t1, 1
        j     tail
done:   ret

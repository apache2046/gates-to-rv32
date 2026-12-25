# void sort(int *v, int n)
sort:   addi  a1, a1, -1
        blez  a1, done
        mv    t0, a0
        mv    t1, a1
pair:   lw    t2, 0(t0)
        lw    t3, 4(t0)
        bleu  t2, t3, keep
        sw    t3, 0(t0)
        sw    t2, 4(t0)
keep:   addi  t0, t0, 4
        addi  t1, t1, -1
        bnez  t1, pair
        j     sort
done:   ret

# struct item { char kind; short count; int price; } *p;
# p->price = p->price + p->count;
        la    t0, item         # t0：p
        lh    t1, 2(t0)        # t1 = p->count    成员的偏移是写程序时就知道的常数
        lw    t2, 4(t0)        # t2 = p->price
        add   t2, t2, t1
        sw    t2, 4(t0)        # 存回去
        lw    a0, 4(t0)        # 再读出来看看
        ebreak

        .data
item:   .byte 7, 0             # +0  kind，后面空一个字节，好让 count 落在 2 的倍数上
        .half 30               # +2  count
        .word 1200             # +4  price

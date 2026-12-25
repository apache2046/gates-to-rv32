# 练习：抄一段存储器，要快
#   void *memcpy(void *dst, const void *src, unsigned n)
#   a0 = 抄到哪里，a1 = 从哪里抄，a2 = 几个字节（可能是 0）；返回值是原来的 dst
# 两个地址都可能不是 4 的倍数。lw、sw 只能用在 4 的倍数的地址上；不许写到目标之外，哪怕多一个字节。
# 要求（抄 1000 个字节，平均每个字节执行几条指令）：
#   dst 和 src 除以 4 的余数相同：不超过 1.6 条
#   余数不同：不超过 2.8 条
# 下面是逐个字节抄的写法：结果是对的，但是慢，每个字节 6 条。

main:   li    sp, 0x1000       # 试跑：make try-memcpy
        la    a0, there
        la    a1, here
        li    a2, 14
        jal   memcpy
        ebreak

memcpy: add   t0, a0, a2       # t0：抄到这里为止
        mv    t1, a0           # t1：当前写到哪里。a0 留着当返回值
        # TODO：在这里加上快的办法，让下面的循环只负责剩下的几个字节

tail:   bgeu  t1, t0, done
        lbu   t2, 0(a1)
        sb    t2, 0(t1)
        addi  a1, a1, 1
        addi  t1, t1, 1
        j     tail
done:   ret

        .data
here:   .ascii "memcpy works!\n"
        .align 2
there:  .zero 16

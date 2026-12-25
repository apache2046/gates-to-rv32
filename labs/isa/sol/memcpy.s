# 抄一段存储器：能整个字地抄就整个字地抄
#   void *memcpy(void *dst, const void *src, unsigned n)

main:   li    sp, 0x1000
        la    a0, there
        la    a1, here
        li    a2, 14
        jal   memcpy
        ebreak

memcpy: add   t0, a0, a2       # t0：抄到这里为止
        mv    t1, a0           # t1：当前写到哪里。a0 留着当返回值
        li    t2, 8
        bltu  a2, t2, tail     # 太短，不值得折腾

# ① 先抄几个字节，让写的地址变成 4 的倍数
head:   andi  t2, t1, 3
        beqz  t2, body
        lbu   t2, 0(a1)
        sb    t2, 0(t1)
        addi  a1, a1, 1
        addi  t1, t1, 1
        j     head

body:   andi  t3, t0, -4       # t3：整字的部分到这里为止
        andi  t4, a1, 3        # t4：读的地址除以 4 的余数
        bnez  t4, shifted

# ② 读的地址也正好对齐：一次一个字
words:  lw    t2, 0(a1)
        addi  a1, a1, 4
        sw    t2, 0(t1)
        addi  t1, t1, 4
        bltu  t1, t3, words
        j     tail

# ③ 没对齐：要的 4 个字节跨在两个字上。上一个字的高位接下一个字的低位
shifted:
        sub   a1, a1, t4       # 退回到对齐的地址
        slli  t5, t4, 3        # 上一个字右移 8 × t4 位
        neg   t6, t5           # 下一个字左移 32 − 8 × t4 位（移位只看低 5 位，所以取负就行）
        lw    a3, 0(a1)        # a3：上一个字
merge:  lw    a4, 4(a1)        # a4：下一个字
        srl   t2, a3, t5
        sll   a3, a4, t6
        or    t2, t2, a3
        sw    t2, 0(t1)
        mv    a3, a4
        addi  a1, a1, 4
        addi  t1, t1, 4
        bltu  t1, t3, merge
        add   a1, a1, t4       # 回到真正该读的位置

# ④ 剩下不满 4 个的字节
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

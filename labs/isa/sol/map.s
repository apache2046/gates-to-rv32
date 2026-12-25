# 对数组的每个元素调用一次函数
#   void map(int (*f)(int), int *v, int n)      v[i] = f(v[i])

main:   li    sp, 0x1000
        la    a0, double
        la    a1, array
        li    a2, 4
        jal   map
        ebreak

double: add   a0, a0, a0
        ret

map:    addi  sp, sp, -16
        sw    ra, 12(sp)       # 要调用别人，ra 会被改掉
        sw    s0, 8(sp)        # 下面三个数在每次调用之后都还要用，得住在 s 寄存器里；
        sw    s1, 4(sp)        # 而 s 寄存器归调用者，用之前先存
        sw    s2, 0(sp)
        mv    s0, a0           # s0：f
        mv    s1, a1           # s1：当前元素的地址
        mv    s2, a2           # s2：还剩几个
next:   beqz  s2, done
        lw    a0, 0(s1)
        jalr  s0               # a0 = f(a0)
        sw    a0, 0(s1)
        addi  s1, s1, 4
        addi  s2, s2, -1
        j     next
done:   lw    s2, 0(sp)
        lw    s1, 4(sp)
        lw    s0, 8(sp)
        lw    ra, 12(sp)
        addi  sp, sp, 16
        ret

        .data
array:  .word 1, 2, 3, 4

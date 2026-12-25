# 里程碑 4 的参考答案

# length：一次看 4 个字节。orc.b 把不是 0 的字节变成 FF，所以“一个 0 也没有”就是整个字等于 -1
length:
        li    a2, -1
        mv    t0, a0
1:      lw    t1, 0(t0)
        addi  t0, t0, 4
        orc.b t1, t1
        beq   t1, a2, 1b
        not   t1, t1               # 现在是 0 的字节变成 FF，别的是 00
        ctz   t1, t1               # 小端：地址最小的字节在最低位，所以从低位数起
        srli  t1, t1, 3            # 位数变成字节数
        sub   t0, t0, a0
        add   a0, t0, t1
        addi  a0, a0, -4           # t0 多走了 4
        ret

# clamp：max 管下限，min 管上限，没有分支
clamp:
        lw    t0, 0(a0)
        addi  a1, a1, -1           # 放在这里，lw 的结果就不用等
        max   t0, t0, a2
        min   t0, t0, a3
        sw    t0, 0(a0)
        addi  a0, a0, 4
        bnez  a1, clamp
        ret

swap:
        lw    t0, 0(a0)
        addi  a1, a1, -1
        rev8  t0, t0
        sw    t0, 0(a0)
        addi  a0, a0, 4
        bnez  a1, swap
        ret

count:
        li    a5, 0
1:      lw    t0, 0(a0)
        addi  a1, a1, -1
        cpop  t0, t0
        add   a5, a5, t0
        addi  a0, a0, 4
        bnez  a1, 1b
        mv    a0, a5
        ret

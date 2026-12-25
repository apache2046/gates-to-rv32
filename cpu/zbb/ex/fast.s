# 里程碑 4：用新指令改写四个函数。下面是只用 RV32I 的写法，结果都对，就是慢。
# 参数在 a0、a1……，返回值放 a0，可以随便用 t0 – t6 和 a0 – a7，别的寄存器要保持原样。
# 检查：make ex-fast（数据每次都不同；它会打印每个函数原来和现在各用几个周期）

# length：a0 = 字符串的地址（4 的倍数），以 0 结尾。返回长度
length:
        mv    t0, a0
1:      lbu   t1, 0(t0)
        addi  t0, t0, 1
        bnez  t1, 1b
        sub   a0, t0, a0
        addi  a0, a0, -1
        ret

# clamp：把 a0 开始的 a1 个有符号数限制在 a2 – a3 之间，就地改写。a1 至少是 1
clamp:
        lw    t0, 0(a0)
        addi  a1, a1, -1
        bge   t0, a2, 1f           # 不小于下限
        mv    t0, a2
1:      ble   t0, a3, 2f           # 不大于上限
        mv    t0, a3
2:      sw    t0, 0(a0)
        addi  a0, a0, 4
        bnez  a1, clamp
        ret

# swap：把 a0 开始的 a1 个字各自倒转字节序，就地改写。网络协议规定高位字节在前，RISC-V 正好相反
swap:
        li    a2, 0xFF00
1:      lw    t0, 0(a0)
        addi  a1, a1, -1
        srli  t1, t0, 24           # 最高的字节到最低
        srli  t2, t0, 8
        and   t2, t2, a2
        or    t1, t1, t2
        and   t2, t0, a2
        slli  t2, t2, 8
        or    t1, t1, t2
        slli  t0, t0, 24           # 最低的字节到最高
        or    t0, t0, t1
        sw    t0, 0(a0)
        addi  a0, a0, 4
        bnez  a1, 1b
        ret

# count：a0 开始的 a1 个字里一共有几个 1。返回总数
count:
        li    a2, 0x55555555
        li    a3, 0x33333333
        li    a4, 0x0F0F0F0F
        li    a5, 0
1:      lw    t0, 0(a0)
        addi  a1, a1, -1
        srli  t1, t0, 1            # 每 2 位里有几个 1
        and   t1, t1, a2
        sub   t0, t0, t1
        srli  t1, t0, 2            # 每 4 位
        and   t1, t1, a3
        and   t0, t0, a3
        add   t0, t0, t1
        srli  t1, t0, 4            # 每 8 位
        add   t0, t0, t1
        and   t0, t0, a4
        slli  t1, t0, 8            # 四个字节加到最高的字节里
        add   t0, t0, t1
        slli  t1, t0, 16
        add   t0, t0, t1
        srli  t0, t0, 24
        add   a5, a5, t0
        addi  a0, a0, 4
        bnez  a1, 1b
        mv    a0, a5
        ret

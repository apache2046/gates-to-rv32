# 练习 7　写出函数 gcd：a0 = a0 和 a1 的最大公约数
# 遵守调用约定，不许用除法指令
        li    sp, 0x10000
        li    s0, 111          # 主程序在用 s0、s1，gcd 不许改掉
        li    s1, 222
        la    t0, x
        lw    a0, 0(t0)
        lw    a1, 4(t0)
        call  gcd
        ebreak

gcd:    # 从这里往下写

        ret

        .data
x:      .word 48
y:      .word 18

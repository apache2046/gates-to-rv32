# 写一段程序，让 hunt/ 里的三颗坏处理器全部露馅：送出的数和正确的不一样，或者停不下来
# 下面是 sum.asm 的原样，三颗坏处理器都能算出 55，一颗也没有抓住。把它换成你自己的程序，不超过 16 条
        set r0, 10
        set r1, 0
        set r2, 0
        set r3, 1
loop:   add r1, r1, r3
        add r2, r2, r1
        jne r1, loop
        out r2
stop:   jne r3, stop

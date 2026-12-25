# GCC 用 -O1 编译出来的三个函数（去掉了汇编指示符，标号换了名字）
f1:     srai  a5, a0, 31
        xor   a0, a5, a0
        sub   a0, a0, a5
        ret

f2:     mv    a4, a0
        lbu   a5, 0(a0)
        beq   a5, zero, zero2
        li    a0, 0
        li    a3, 32
loop2:  sub   a5, a5, a3
        seqz  a5, a5
        add   a0, a0, a5
        addi  a4, a4, 1
        lbu   a5, 0(a4)
        bne   a5, zero, loop2
        ret
zero2:  li    a0, 0
        ret

f3:     slli  a5, a1, 2
        addi  a5, a5, -4
        add   a5, a0, a5
        bgeu  a0, a5, done3
loop3:  lw    a4, 0(a0)
        lw    a3, 0(a5)
        sw    a3, 0(a0)
        sw    a4, 0(a5)
        addi  a0, a0, 4
        addi  a5, a5, -4
        bltu  a0, a5, loop3
done3:  ret

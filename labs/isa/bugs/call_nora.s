# quad(x) = twice(twice(x))，结果留在 a0
main:   li    sp, 0x1000
        li    a0, 10
        jal   quad
        ebreak

quad:   jal   twice
        jal   twice
        ret

twice:  add   a0, a0, a0
        ret

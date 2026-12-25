# 初学者最常写错的几种样子，汇编器各怎么说
        li    a0, 5000
        addi  a0, a0, 5000
        subi  a0, a0, 1
        add   a0, a0, 1
        lw    a1, a0
        mov   a2, a0
        add   a3, a0, A1
        beq   a0, a1, lop
loop:   ebreak

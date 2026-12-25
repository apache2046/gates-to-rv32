# RV32I 要实现的 37 条指令，各一条，按六组排列。只用来看译码器的输出（make decode-all37），不是用来运行的
        add   a0, a1, a2       # 寄存器运算
        sub   a0, a1, a2
        sll   a0, a1, a2
        slt   a0, a1, a2
        sltu  a0, a1, a2
        xor   a0, a1, a2
        srl   a0, a1, a2
        sra   a0, a1, a2
        or    a0, a1, a2
        and   a0, a1, a2
        addi  a0, a1, 5        # 常数运算
        slti  a0, a1, 5
        sltiu a0, a1, 5
        xori  a0, a1, 5
        ori   a0, a1, 5
        andi  a0, a1, 5
        slli  a0, a1, 5
        srli  a0, a1, 5
        srai  a0, a1, 5
        lb    a0, 5(a1)        # 取数
        lh    a0, 6(a1)
        lw    a0, 8(a1)
        lbu   a0, 5(a1)
        lhu   a0, 6(a1)
        sb    a2, 5(a1)        # 存数
        sh    a2, 6(a1)
        sw    a2, 8(a1)
to:     beq   a1, a2, to       # 条件分支
        bne   a1, a2, to
        blt   a1, a2, to
        bge   a1, a2, to
        bltu  a1, a2, to
        bgeu  a1, a2, to
        jal   a0, to           # 跳转与大常数
        jalr  a0, 8(a1)
        lui   a0, 5
        auipc a0, 5

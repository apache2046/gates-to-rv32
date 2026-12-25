# li 是伪指令：汇编器根据常数的大小，把它换成一条或两条真正的指令
        li    a0, 5              # 放得进 12 位：一条 addi
        li    a1, 0x12345000     # 低 12 位全是 0：一条 lui
        li    a2, 0xDEADBEEF     # 一般情况：lui + addi
        li    a3, -1             # 0xFFFFFFFF 看着大，其实就是 −1
        ebreak

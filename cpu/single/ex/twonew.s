# 练习 twonew 的测试程序。新指令的结果，和只用老指令算出来的比。停机时 a0 = 0 表示全对，否则是出错的编号
# 汇编器不认识你的指令，用 .insn 写：格式 r，opcode，funct3，funct7，rd，rs1，rs2
        la    s0, data
        li    a0, 1
        li    t0, 8
        .insn r CUSTOM_0, 2, 0, a1, s0, t0      # lwx a1, s0, t0
        li    t1, 0x33333333
        bne   a1, t1, done
        li    a0, 2
        addi  s1, s0, 12
        li    t0, -8
        .insn r CUSTOM_0, 2, 0, a1, s1, t0      # 偏移是负数
        li    t1, 0x22222222
        bne   a1, t1, done
        li    a0, 3
        li    t0, 100
        auipc a2, 0                             # a2 = 这条指令的地址
        .insn r CUSTOM_0, 0, 0, a1, zero, t0    # addpc a1, t0：它自己的地址是 a2 + 4
        addi  a2, a2, 104
        bne   a1, a2, done
        li    a0, 0
done:   ebreak
        .align 2
data:   .word 0x11111111, 0x22222222, 0x33333333, 0x44444444

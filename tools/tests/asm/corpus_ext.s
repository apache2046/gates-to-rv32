# 第二份语料：A 扩展、Zifencei、.insn、新加的伪指令和数据指示符，以及全部 c.* 指令。
# test_rvasm.py 用 rvasm 和 GNU as 各汇编一遍，要求逐字节相同。
        .option norvc
        .equ    OFF, 12
start:
        # ---- A 扩展
        lr.w         a0, (a1)
        lr.w.aq      a0, (a1)
        lr.w.aqrl    s11, (t6)
        sc.w         a0, a2, (a1)
        sc.w.rl      a0, a2, 0(a1)
        sc.w.aqrl    x0, x31, (sp)
        amoswap.w    t0, t1, (t2)
        amoadd.w     a0, a1, (a2)
        amoxor.w     a3, a4, (a5)
        amoand.w     a6, a7, (s0)
        amoor.w      s1, s2, (s3)
        amomin.w     s4, s5, (s6)
        amomax.w     s7, s8, (s9)
        amominu.w    s10, s11, (t3)
        amomaxu.w    t4, t5, (t6)
        amoadd.w.aq  a0, a1, (a2)
        amoadd.w.rl  a0, a1, (a2)
        amoadd.w.aqrl zero, a1, (a2)
        amoswap.w.aqrl a0, zero, (a2)
        amomaxu.w.rl t4, t5, (t6)

        # ---- fence 家族、计数器、别的伪指令
        fence.i
        fence.tso
        pause
        fence   r, rw
        rdcycle    a0
        rdtime     a1
        rdinstret  a2
        rdcycleh   a3
        rdtimeh    a4
        rdinstreth a5
        zext.b  a0, a1
        jalr    ra, t0, 16
        jalr    zero, t0, -4
        unimp
        csrr    a0, cycle
        csrr    a1, instreth
        csrw    mcounteren, a2
        csrr    a3, mconfigptr
        csrr    a4, mstatush
        csrw    menvcfg, a5
        csrr    a6, mcountinhibit
        csrr    a7, satp

        # ---- .insn
        .insn r CUSTOM_0, 0, 0, a0, a1, a2
        .insn r CUSTOM_1, 7, 127, x31, x30, x29
        .insn r 0x0b, 3, 1, t0, t1, t2
        .insn r OP, 0, 1, a0, a1, a2
        .insn i CUSTOM_2, 2, a0, a1, -1
        .insn i LOAD, 2, a0, 8(sp)
        .insn i 0x13, 0, a0, OFF(sp)
        .insn s CUSTOM_3, 5, a0, -2048(a1)
        .insn sb BRANCH, 1, a0, a1, start
        .insn b CUSTOM_0, 1, a0, a1, end
        .insn u CUSTOM_1, a0, 0xfffff
        .insn u LUI, a0, 0x12345
        .insn uj JAL, ra, start
        .insn j CUSTOM_0, ra, end
        .insn 0x00b5050b
        .insn 4, 0x0000202b
        .insn 0x0001
        .insn 2, 0x8082

        # ---- 明写的压缩指令：每一条，以及立即数的边界
        .option rvc
        c.addi4spn a0, sp, 4
        c.addi4spn s0, sp, 1020
        c.addi4spn a5, sp, 0x155 * 4 & 0x3fc
        c.lw    a0, 0(a1)
        c.lw    s0, 124(a5)
        c.lw    s1, 64(s0)
        c.sw    a0, 0(a1)
        c.sw    a5, 124(s0)
        c.sw    a4, 4(a3)
        c.nop
        c.addi  a0, 1
        c.addi  t6, -32
        c.addi  sp, 31
        c.li    a0, 0
        c.li    s11, 31
        c.li    t0, -32
        c.addi16sp sp, 16
        c.addi16sp sp, -512
        c.addi16sp sp, 496
        c.lui   a0, 1
        c.lui   t6, 31
        c.lui   a0, 0xfffe0
        c.lui   ra, 0xfffff
        c.srli  a0, 1
        c.srli  s0, 31
        c.srai  a5, 1
        c.srai  s1, 31
        c.andi  a0, 0
        c.andi  a1, -32
        c.andi  a2, 31
        c.sub   a0, a5
        c.xor   s0, s1
        c.or    a4, a3
        c.and   a2, a1
        c.slli  a0, 1
        c.slli  t6, 31
        c.lwsp  a0, 0(sp)
        c.lwsp  ra, 252(sp)
        c.lwsp  t6, 32(sp)
        c.swsp  a0, 0(sp)
        c.swsp  zero, 252(sp)
        c.swsp  t6, 64(sp)
        c.jr    ra
        c.jr    t0
        c.jalr  t1
        c.mv    a0, t6
        c.mv    t6, a0
        c.add   a0, t6
        c.add   sp, a0
        c.ebreak
        c.unimp
1:      c.j     1b
        c.jal   1b
        c.beqz  a0, 1b
        c.bnez  s0, 1f
        c.j     1f
        c.jal   1f
1:      c.beqz  a5, 1b
        c.bnez  a5, 1b
        .option norvc

        # ---- 数据
        .data
        .balign 4
        .short  1, -1, 0xffff
        .2byte  0x1234
        .long   0x12345678, start
        .4byte  -1
        .dword  1, -1, 0x123456789abcdef0
        .quad   0xffffffffffffffff
        .text
end:    nop

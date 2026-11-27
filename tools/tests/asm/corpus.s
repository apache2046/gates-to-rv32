# rvasm test corpus: every instruction, pseudo-instruction and directive appears
# at least once. test_rvasm.py assembles it with rvasm and with GNU as + ld and
# requires byte-identical images (GNU as has no // comments; the test turns them
# into # before handing the file to GNU as).

        .option norvc
        .equ    UART, 0x10000000
        .set    COUNT, 10
        .equ    NEG, -2048
        .equ    MASK, (1 << 12) - 1             // 0xfff
        .equ    PREC, 1 | 4 - 1                 # GNU precedence: (1 | 4) - 1 = 4
        .equ    SHIFTY, 1 + 2 << 3              # 1 + (2 << 3) = 17
        .equ    TABLE_LEN, table_end - table    # labels defined further down

        .section .text
        .globl  _start
        .global helper
        .type   _start, @function
_start:
        j       reset
        .org    0x10                            # zero fill up to section offset 0x10
reset:
        # ---- U-type and J-type
        lui     a0, 0x12345
        lui     a1, 0xfffff
        lui     a2, 0
        auipc   a3, 0
        auipc   t0, 0x80000
        jal     ra, helper
        jal     helper                          // pseudo: rd = ra
        jal     x0, 1f
1:      jalr    ra, 4(t0)
        jalr    zero, -2048(a5)
        jalr    s1, 2047(s2)
        jalr    t0                              # pseudo: jalr ra, 0(t0)
        jalr    ra, (t0)

        # ---- branches, forward and backward, numeric and named labels
2:      beq     a0, a1, 2b
        bne     a2, a3, 3f
        blt     a4, a5, 2b
        bge     a6, a7, 3f
        bltu    s0, s1, _start
        bgeu    s10, s11, .Lnext
3:
.Lnext:
1:      beq     x0, x0, 1b                      # 1b refers to the label on this line
        bne     x1, x2, 1f
1:      bne     x3, x4, 1b

        # ---- loads and stores
        lb      a0, -2048(sp)
        lh      a1, 2047(sp)
        lw      a2, 0(sp)
        lbu     a3, (gp)
        lhu     a4, 8 ( tp )
        sb      a0, -1(sp)
        sh      a1, 2047(fp)
        sw      a2, -2048(s0)
        sw      t6, (sp)

        # ---- immediate ALU
        addi    a0, a0, -2048
        addi    a0, a0, 2047
        slti    t0, t1, -1
        sltiu   t2, t3, -1                      # compares with 0xffffffff
        xori    t4, t5, 0x7ff
        ori     s2, s3, -0x800
        andi    s4, s5, MASK >> 1
        slli    s6, s7, 0
        srli    s8, s9, 31
        srai    x31, x30, 17

        # ---- register ALU
        add     x1, x2, x3
        sub     x4, x5, x6
        sll     x7, x8, x9
        slt     x10, x11, x12
        sltu    x13, x14, x15
        xor     x16, x17, x18
        srl     x19, x20, x21
        sra     x22, x23, x24
        or      x25, x26, x27
        and     x28, x29, x0
        ADD     a0, a1, a2                      # mnemonics are case-insensitive

        # ---- RV32M
        mul     a0, a1, a2
        mulh    a3, a4, a5
        mulhsu  a6, a7, s0
        mulhu   s1, s2, s3
        div     t0, t1, t2
        divu    t3, t4, t5
        rem     t6, s4, s5
        remu    s6, s7, s8

        # ---- fence, system, CSR
        fence
        fence   rw, w
        fence   iorw, iorw
        fence   i, o
        ecall
        ebreak
        mret
        wfi
        csrrw   a0, mstatus, a1
        csrrs   a2, misa, x0
        csrrc   a3, mie, a4
        csrrwi  a5, mtvec, 0
        csrrsi  a6, mscratch, 31
        csrrci  a7, mepc, 0x10
        csrrs   t0, 0xfff, zero
        csrrw   x0, 0, t1
        csrr    a0, mcause
        csrr    a1, mtval
        csrr    a2, mip
        csrr    a3, mcycle
        csrr    a4, minstret
        csrr    a5, mcycleh
        csrr    a6, minstreth
        csrr    a7, mvendorid
        csrr    s0, marchid
        csrr    s1, mimpid
        csrr    s2, mhartid
        csrr    s3, 0x300
        csrw    mstatus, a0
        csrs    mie, a1
        csrc    mip, a2
        csrwi   mtvec, 1
        csrsi   mstatus, 8
        csrci   mstatus, 31

        # ---- pseudo-instructions
        nop
        mv      a0, a1
        not     a2, a3
        neg     a4, a5
        seqz    a6, a7
        snez    s0, s1
        sltz    s2, s3
        sgtz    s4, s5
        beqz    a0, 4f
        bnez    a1, 4f
        blez    a2, 4f
        bgez    a3, 4f
        bltz    a4, 4f
        bgtz    a5, 4f
        bgt     a0, a1, 4f
        ble     a2, a3, 4f
        bgtu    a4, a5, 4f
        bleu    a6, a7, 4f
4:      j       4b
        jr      t0
        ret
        call    helper
        tail    helper
        la      a0, msg
        la      a1, table_end
        la      a2, _start
        la      a3, .                           # the current address

        # ---- li: every shape and the boundaries between them
        li      a0, 0
        li      a0, 2047
        li      a0, -2048
        li      a0, 0x7ff
        li      a0, 0x800
        li      a0, -2049
        li      a0, 0xfffff800
        li      a0, 0xfffff7ff
        li      a0, 0x80000000
        li      a0, 0x7fffffff
        li      a0, 0x7ffff800
        li      a0, 0xffffffff
        li      a0, -1
        li      a0, 0x12345678
        li      a0, 0x1000
        li      a0, 0xfffff000
        li      a0, -0x80000000
        li      t1, UART
        li      t2, COUNT * 3
        li      t3, NEG
        li      t4, PREC
        li      t5, SHIFTY
        li      t6, 'A'
        li      s0, '#'                         # not a comment inside a character literal
        li      s1, ','
        li      s2, '\n'
        li      s3, 010                         # octal: 8
        li      s4, 0b1011
        li      s5, -7 / 2                      # truncates toward zero: -3
        li      s6, -7 % 2                      # -1
        li      s7, ~0x0f & 0xff
        li      s8, (3 + 4) * 5 - 6
        LI      s9, MASK                        // pseudo-instructions too

        # ---- %hi / %lo
        lui     a0, %hi(table)
        addi    a0, a0, %lo(table)
        lw      a1, %lo(table)(a0)
        sw      a1, %lo(table + 4)(a0)
        lui     a2, %hi(0x12345fff)
        addi    a2, a2, %lo(0x12345fff)
        lui     a3, %hi(msg)
        lbu     a4, %lo(msg)(a3)

        # ---- far branches: the largest 4-aligned offsets, -4096 and +4092
far_back:
        nop
        .zero   4092
        beq     a0, a1, far_back                # offset -4096
        bltu    a0, a1, far_fwd                 # offset +4092
        .space  4088
far_fwd:
        jal     x0, far_back

        // ---- data inside .text, then alignment padding
        .byte   0x5a
        .align  2                               # pads 0x00 and one c.nop (as GNU as does)
helper: addi    sp, sp, -16
        sw      ra, 12(sp)
        lw      ra, 12(sp)
        addi    sp, sp, 16
        ret
        .size   helper, . - helper
        .half   0x1234
        .balign 16                              # pads a c.nop and three nops
        .word   0xcafef00d, helper
5:      j       5b
lbl_a:  lbl_b:  nop                             # two labels on one line

        .data
        .align  2
table:
        .word   1, -1, 0x7fffffff, 0x80000000, 0xffffffff
        .word   table, table_end, _start + 8, TABLE_LEN, msg - table
        .word   'A', ~0, -'a', 010, 0b1011, PREC, SHIFTY, NEG
        .half   0x1234, -1, 0xffff, -32768
        .byte   1, 2, 255, -128, 'z', '\n', '\\', '\'', '#', ','
        .balign 4
table_end:
msg:    .ascii  "hi, \"rv\"\t\\ # not a comment // nor this\n"
        .asciz  "zero\0end"
        .string "str", "two"
        .ascii  "\101\102\0123"                 # octal escapes: A, B, \012, 3
        .ascii  "中文"                           # UTF-8 bytes
        .zero   3
        .space  5
        .align  3
        .org    0x100                           # section-relative, zero fill
        .word   0xdeadbeef

        .text
back_in_text:
        la      t0, ro
        call    far_back
        lw      a0, %lo(ro)(t0)

        .data
        .word   back_in_text, ro

        .section .rodata
        .balign 32                              # larger than the .text alignment
ro:     .word   ro, 0x600df00d
        .byte   7

        .section .text
        bnez    a0, back_in_text
        .byte   0x77                            # .text ends unaligned: padded with 00, c.nop, nops

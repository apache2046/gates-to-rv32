// rvc.cpp —— 压缩指令：每条 16 位指令都等价于一条 32 位指令，这里把它翻译出来。
//
// 按 op（最低两位）和 funct3（最高三位）分派。xs、xd 是只有 3 位的寄存器号，表示 x8 – x15。
// 手册里标为“保留”的、留给自定义扩展的、只属于 RV64 或浮点的编码，一律返回 0（非法指令）。
#include "rv32.h"

namespace {
uint32_t enc_i(uint32_t op, uint32_t rd, uint32_t f3, uint32_t rs1, uint32_t imm) {
    return imm << 20 | rs1 << 15 | f3 << 12 | rd << 7 | op;
}
uint32_t enc_r(uint32_t rd, uint32_t f3, uint32_t rs1, uint32_t rs2, uint32_t f7) {
    return f7 << 25 | rs2 << 20 | rs1 << 15 | f3 << 12 | rd << 7 | OP_REG;
}
uint32_t enc_sw(uint32_t rs2, uint32_t rs1, uint32_t imm) {
    return bits(imm, 11, 5) << 25 | rs2 << 20 | rs1 << 15 | 2 << 12 | bits(imm, 4, 0) << 7
        | OP_STORE;
}
uint32_t enc_b(uint32_t f3, uint32_t rs1, uint32_t imm) {
    return bits(imm, 12, 12) << 31 | bits(imm, 10, 5) << 25 | rs1 << 15 | f3 << 12
        | bits(imm, 4, 1) << 8
         | bits(imm, 11, 11) << 7 | OP_BRANCH;
}
uint32_t enc_jal(uint32_t rd, uint32_t imm) {
    return bits(imm, 20, 20) << 31 | bits(imm, 10, 1) << 21 | bits(imm, 11, 11) << 20
        | bits(imm, 19, 12) << 12
         | rd << 7 | OP_JAL;
}
}  // namespace

uint32_t expand_rvc(uint32_t c, const char** name, const char** format) {
    // is(…)：记下助记符和操作数的写法（反汇编用，见 disasm.cpp），返回等价的 32 位指令
    const auto is = [&](const char* n, const char* f, uint32_t insn) {
        if (name) *name = n;
        if (format) *format = f;
        return insn;
    };
    const uint32_t rd = bits(c, 11, 7), rs2 = bits(c, 6, 2);
    const uint32_t xs = 8 + bits(c, 9, 7), xd = 8 + bits(c, 4, 2);
    const uint32_t bit12 = bits(c, 12, 12), imm6 = sext(bit12 << 5 | rs2, 6);    // 多数算术指令的 6 位立即数

    switch (bits(c, 1, 0) << 4 | bits(c, 15, 13)) {              // 十六进制的十位是 op，个位是 funct3
    // ── op = 00 ──
    case 0x00: {
        const uint32_t imm = bits(c, 10, 7) << 6 | bits(c, 12, 11) << 4 | bits(c, 5, 5) << 3
                           | bits(c, 6, 6) << 2;
        // 全 0 的编码落在这里：非法
        return imm ? is("c.addi4spn", "d, s, i", enc_i(OP_IMM, xd, 0, 2, imm)) : 0;
    }
    case 0x02: case 0x06: {
        const uint32_t imm = bits(c, 5, 5) << 6 | bits(c, 12, 10) << 3 | bits(c, 6, 6) << 2;
        if (c >> 15) return is("c.sw", "t, S(s)", enc_sw(xd, xs, imm));
        return is("c.lw", "d, i(s)", enc_i(OP_LOAD, xd, 2, xs, imm));
    }
    // ── op = 01 ──
    case 0x10:
        if (rd == 0) return is("c.nop", imm6 ? "i" : "", enc_i(OP_IMM, 0, 0, 0, imm6));
        return is("c.addi", "d, i", enc_i(OP_IMM, rd, 0, rd, imm6));
    case 0x11: case 0x15: {
        const uint32_t imm = sext(bit12 << 11 | bits(c, 8, 8) << 10 | bits(c, 10, 9) << 8
                                  | bits(c, 6, 6) << 7 | bits(c, 7, 7) << 6 | bits(c, 2, 2) << 5
                                  | bits(c, 11, 11) << 4 | bits(c, 5, 3) << 1, 12);
        return c >> 15 ? is("c.j", "j", enc_jal(0, imm)) : is("c.jal", "j", enc_jal(1, imm));
    }
    case 0x12:
        return is("c.li", "d, i", enc_i(OP_IMM, rd, 0, 0, imm6));
    case 0x13:
        if (imm6 == 0) return 0;
        if (rd == 2) {                                           // rd 是 sp 时是另一条指令，立即数的排法也不同
            const uint32_t imm = sext(bit12 << 9 | bits(c, 4, 3) << 7 | bits(c, 5, 5) << 6
                                      | bits(c, 2, 2) << 5 | bits(c, 6, 6) << 4, 10);
            return is("c.addi16sp", "d, i", enc_i(OP_IMM, 2, 0, 2, imm));
        }
        return is("c.lui", "d, u", imm6 << 12 | rd << 7 | OP_LUI);
    case 0x14:
        switch (bits(c, 11, 10)) {
        // RV32 的移位量只有 5 位
        case 0: return bit12 ? 0 : is("c.srli", "d, h", enc_i(OP_IMM, xs, 5, xs, rs2));
        case 1: return bit12 ? 0 : is("c.srai", "d, h", enc_i(OP_IMM, xs, 5, xs, 0x400 | rs2));
        case 2: return is("c.andi", "d, i", enc_i(OP_IMM, xs, 7, xs, imm6));
        }
        if (bit12) return 0;                                     // c.subw、c.addw 只属于 RV64
        switch (bits(c, 6, 5)) {
        case 0:  return is("c.sub", "d, t", enc_r(xs, 0, xs, xd, 0x20));
        case 1:  return is("c.xor", "d, t", enc_r(xs, 4, xs, xd, 0));
        case 2:  return is("c.or", "d, t", enc_r(xs, 6, xs, xd, 0));
        default: return is("c.and", "d, t", enc_r(xs, 7, xs, xd, 0));
        }
    case 0x16: case 0x17: {
        const uint32_t imm = sext(bit12 << 8 | bits(c, 6, 5) << 6 | bits(c, 2, 2) << 5
                                  | bits(c, 11, 10) << 3 | bits(c, 4, 3) << 1, 9);
        const bool ne = bits(c, 13, 13);
        return is(ne ? "c.bnez" : "c.beqz", "s, b", enc_b(ne, xs, imm));
    }
    // ── op = 10 ──
    case 0x20:
        return bit12 ? 0 : is("c.slli", "d, h", enc_i(OP_IMM, rd, 1, rd, rs2));
    case 0x22: {
        const uint32_t imm = bits(c, 3, 2) << 6 | bit12 << 5 | bits(c, 6, 4) << 2;
        return rd ? is("c.lwsp", "d, i(s)", enc_i(OP_LOAD, rd, 2, 2, imm)) : 0;
    }
    case 0x24:
        if (rs2 && bit12) return is("c.add", "d, t", enc_r(rd, 0, rd, rs2, 0));
        if (rs2) return is("c.mv", "d, t", enc_r(rd, 0, 0, rs2, 0));
        if (rd && bit12) return is("c.jalr", "s", enc_i(OP_JALR, 1, 0, rd, 0));
        if (rd) return is("c.jr", "s", enc_i(OP_JALR, 0, 0, rd, 0));
        return bit12 ? is("c.ebreak", "", 0x00100073) : 0;
    case 0x26:
        return is("c.swsp", "t, S(s)", enc_sw(rs2, 2, bits(c, 8, 7) << 6 | bits(c, 12, 9) << 2));
    default:                                                     // 浮点的取数存数、保留的编码
        return 0;
    }
}

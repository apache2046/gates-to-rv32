// ALU 的操作码。前十个还是原来的 {指令第 30 位, funct3}，最前面补一个 0。
// andn、orn、xnor 的第 30 位也是 1，照同一个规则编号；其余 14 种最高位是 1，低四位随意
package alu_pkg;
    typedef enum logic [4:0] {
        ALU_ADD   = 5'b0_0000,     // 加
        ALU_SUB   = 5'b0_1000,     // 减
        ALU_SLL   = 5'b0_0001,     // 逻辑左移
        ALU_SLT   = 5'b0_0010,     // 有符号小于，则结果为 1
        ALU_SLTU  = 5'b0_0011,     // 无符号小于，则结果为 1
        ALU_XOR   = 5'b0_0100,     // 按位异或
        ALU_SRL   = 5'b0_0101,     // 逻辑右移
        ALU_SRA   = 5'b0_1101,     // 算术右移
        ALU_OR    = 5'b0_0110,     // 按位或
        ALU_AND   = 5'b0_0111,     // 按位与
        // ── Zbb ──
        ALU_XNOR  = 5'b0_1100,     // 异或，b 先取反
        ALU_ORN   = 5'b0_1110,     // 或，b 先取反
        ALU_ANDN  = 5'b0_1111,     // 与，b 先取反
        ALU_ROL   = 5'b1_0001,     // 循环左移
        ALU_ROR   = 5'b1_0101,     // 循环右移
        ALU_MIN   = 5'b1_0100,     // 较小的，有符号
        ALU_MINU  = 5'b1_0011,     // 较小的，无符号
        ALU_MAX   = 5'b1_0110,     // 较大的，有符号
        ALU_MAXU  = 5'b1_0111,     // 较大的，无符号
        ALU_CLZ   = 5'b1_1000,     // 前导零的个数
        ALU_CTZ   = 5'b1_1001,     // 末尾零的个数
        ALU_CPOP  = 5'b1_1010,     // 1 的个数
        ALU_SEXTB = 5'b1_1100,     // 最低的字节做符号扩展
        ALU_SEXTH = 5'b1_1101,     // 最低的半字做符号扩展
        ALU_ZEXTH = 5'b1_1110,     // 最低的半字高位补 0
        ALU_ORCB  = 5'b1_1111,     // 每个字节：是 0 就留 0，否则变成 FF
        ALU_REV8  = 5'b1_0000      // 四个字节倒过来排
    } alu_op_t;
endpackage

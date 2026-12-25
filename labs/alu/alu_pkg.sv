// ALU 做哪一种运算的编号。编码取自 RV32I 指令里的 {funct7 的第 5 位, funct3}，
// 这样处理器的译码器可以把指令里的这 4 位几乎原样送过来。
// 用的时候写全名：alu_pkg::ALU_ADD、alu_pkg::alu_op_t
package alu_pkg;
    typedef enum logic [3:0] {
        ALU_ADD  = 4'b0000,     // 加
        ALU_SUB  = 4'b1000,     // 减
        ALU_SLL  = 4'b0001,     // 逻辑左移
        ALU_SLT  = 4'b0010,     // 有符号小于，则结果为 1
        ALU_SLTU = 4'b0011,     // 无符号小于，则结果为 1
        ALU_XOR  = 4'b0100,     // 按位异或
        ALU_SRL  = 4'b0101,     // 逻辑右移
        ALU_SRA  = 4'b1101,     // 算术右移
        ALU_OR   = 4'b0110,     // 按位或
        ALU_AND  = 4'b0111      // 按位与
    } alu_op_t;
endpackage

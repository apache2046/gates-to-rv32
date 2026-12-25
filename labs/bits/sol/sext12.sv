// 把 12 位的有符号数扩展成 32 位，值不变。RV32I 指令里的常数大多只有 12 位，用之前都要这样扩展
`timescale 1ns/1ps
module sext12 (
    input  logic [11:0] imm,
    output logic [31:0] y
);
    assign y = {{20{imm[11]}}, imm};    // 符号位重复 20 遍，接在左边
endmodule

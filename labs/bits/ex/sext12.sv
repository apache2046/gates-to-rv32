// 把 12 位的有符号数扩展成 32 位，值不变。RV32I 指令里的常数大多只有 12 位，用之前都要这样扩展
`timescale 1ns/1ps
module sext12 (
    input  logic [11:0] imm,
    output logic [31:0] y
);
    assign y = {20'b0, imm};            // 你来改：现在左边补的都是 0，负数就错了
endmodule

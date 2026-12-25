// 从 16 位里取出第 i 个十六进制数字。i 是一个输入，所以取哪一段要到运行时才知道
`timescale 1ns/1ps
module digit (
    input  logic [15:0] word,
    input  logic [1:0]  i,              // 0 是最低的那个数字
    output logic [3:0]  y
);
    assign y = word[{i, 2'b00} +: 4];   // 从第 4 × i 位开始，往上数 4 位。后面接两个 0 就是乘 4
endmodule

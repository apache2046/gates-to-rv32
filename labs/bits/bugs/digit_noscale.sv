// 从 16 位里取出第 i 个十六进制数字
`timescale 1ns/1ps
module digit (
    input  logic [15:0] word,
    input  logic [1:0]  i,
    output logic [3:0]  y
);
    assign y = word[{2'b00, i} +: 4];
endmodule

// 两个 8 位无符号数的平均值，小数部分舍去
`timescale 1ns/1ps
module avg (
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    assign y = (a + b) >> 1;            // 你来改：只许改等号右边，不许多声明信号
endmodule

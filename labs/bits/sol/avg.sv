// 两个 8 位无符号数的平均值，小数部分舍去
`timescale 1ns/1ps
module avg (
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    assign y = 8'(({1'b0, a} + {1'b0, b}) >> 1);        // 先扩成 9 位再加，进位才有地方放
endmodule

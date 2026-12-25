// 饱和加法：两个 8 位有符号数相加。装得下就是普通的和；太大就停在 127，太小就停在 −128
`timescale 1ns/1ps
module satadd (
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    logic [7:0] sum;
    logic       over;                   // 溢出了

    assign sum  = a + b;
    assign over = 1'b0;                 // 你来改：什么时候是溢出
    assign y    = over ? 8'h7F : sum;   // 你来改：溢出时，该停在哪一头
endmodule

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
    assign over = (a[7] == b[7]) & (sum[7] != a[7]);    // 同号相加，和却变了号
    assign y    = over ? (a[7] ? 8'h80 : 8'h7F) : sum;  // 负数停在 −128，正数停在 127
endmodule

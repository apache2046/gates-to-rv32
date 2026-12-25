`timescale 1ns/1ps
// 带延迟的全加器，只用来看波形和量时间：输入变了，过 1 ns 输出才跟着变
module fulladd (
    input  logic a, b, cin,
    output logic sum, cout
);
    assign #1 sum  = a ^ b ^ cin;
    assign #1 cout = (a & b) | ((a ^ b) & cin);
endmodule

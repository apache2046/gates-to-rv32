// 把 32 位里的四个字节倒过来排：11223344 变成 44332211
`timescale 1ns/1ps
module bswap32 (
    input  logic [31:0] x,
    output logic [31:0] y
);
    assign y = {x[15:0], x[31:16]};     // 你来改：现在只是把两半对调了
endmodule

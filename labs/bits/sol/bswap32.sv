// 把 32 位里的四个字节倒过来排：11223344 变成 44332211
`timescale 1ns/1ps
module bswap32 (
    input  logic [31:0] x,
    output logic [31:0] y
);
    assign y = {x[7:0], x[15:8], x[23:16], x[31:24]};       // 原来最低的字节，写在最左边
endmodule

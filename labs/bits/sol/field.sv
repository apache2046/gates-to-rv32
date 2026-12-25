// 从 32 位里取出一段，当作有符号数，扩展成 32 位。
// 这一段最低位的编号是 start，一共 len 位；len 是 1 – 32，start + len 不超过 32
`timescale 1ns/1ps
module field (
    input  logic [31:0] word,
    input  logic [4:0]  start,
    input  logic [5:0]  len,
    output logic [31:0] y
);
    logic [31:0] top;                   // 这一段推到最左边，它的符号位就到了第 31 位

    assign top = word << (6'd32 - {1'b0, start} - len);
    assign y   = $signed(top) >>> (6'd32 - len);            // 再拉回来，左边自动补符号位
endmodule

// 用门搭的二选一：sel 为 0 时输出 a，为 1 时输出 b
`timescale 1ns/1ps
module hazard (
    input  logic a,
    input  logic b,
    input  logic sel,
    output wire  y
);
    wire pa, pb;

    and #1 g2 (pa, a, sel);
    and #1 g3 (pb, b, sel);
    or  #1 g4 (y, pa, pb);
endmodule

// 用门搭的二选一：sel 为 0 时输出 a，为 1 时输出 b。每个门标上 1 ns 的延迟。
// not、and、or 是语言自带的门，括号里先写输出，再写输入
`timescale 1ns/1ps
module hazard (
    input  logic a,
    input  logic b,
    input  logic sel,
    output wire  y
);
    wire nsel, pa, pb;

    not #1 g1 (nsel, sel);
    and #1 g2 (pa, a, nsel);       // sel = 0 时放行 a，这条路多过一个非门
    and #1 g3 (pb, b, sel);        // sel = 1 时放行 b
    or  #1 g4 (y, pa, pb);
endmodule

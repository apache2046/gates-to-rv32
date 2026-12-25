// SR 锁存器：两个或非门，各自的输出接到对方的输入上。每个门有 1 ns 的延迟
`timescale 1ns/1ps
module sr_latch (
    input  logic s,         // set：为 1 时把 q 置成 1
    input  logic r,         // reset：为 1 时把 q 清成 0
    output wire  q,
    output wire  qn         // 正常情况下是 q 的反
);
    nor #1 g1 (q,  r, qn);
    nor #1 g2 (qn, s, q);
endmodule

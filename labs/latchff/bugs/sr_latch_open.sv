// SR 锁存器：两个或非门
`timescale 1ns/1ps
module sr_latch (
    input  logic s,
    input  logic r,
    output wire  q,
    output wire  qn
);
    nor #1 g1 (q,  r, qn);
    nor #1 g2 (qn, s, r);
endmodule

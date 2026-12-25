// 和 ../hazard.sv 同样的功能，多了一个与门 g5
`timescale 1ns/1ps
module hazard (
    input  logic a,
    input  logic b,
    input  logic sel,
    output wire  y
);
    wire nsel, pa, pb, both;

    not #1 g1 (nsel, sel);
    and #1 g2 (pa, a, nsel);
    and #1 g3 (pb, b, sel);
    and #1 g5 (both, a, b);        // a、b 都是 1 时，不管 sel 正在怎么变，y 都由它撑住
    or  #1 g4 (y, pa, pb, both);
endmodule

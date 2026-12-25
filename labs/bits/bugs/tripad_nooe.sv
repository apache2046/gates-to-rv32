// 双向引脚
`timescale 1ns/1ps
module tripad (
    input  logic out,
    input  logic oe,
    output logic in,
    inout  wire  pad
);
    assign pad = oe ? out : 1'b0;
    assign in  = pad;
endmodule

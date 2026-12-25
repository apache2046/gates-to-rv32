// 三处两边位宽对不上的写法
`timescale 1ns/1ps
module widths_lint (
    input  logic [3:0] a,
    input  logic [7:0] w,
    output logic [3:0] y_cut,
    output logic [7:0] y_wide,
    output logic       y_same
);
    assign y_cut  = w;
    assign y_wide = a;
    assign y_same = (a == w);
endmodule

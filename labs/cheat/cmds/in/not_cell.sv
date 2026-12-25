// 一个标准单元的模型：功能写成 assign，延迟写在 specify 里
`timescale 1ns/1ps
module not_cell (
    input  wire a,
    output wire y
);
    assign y = ~a;
    specify
        (a => y) = 3;                           // a 变化之后过 3 ns，y 才变
    endspecify
endmodule

module tb_not_cell;
    logic a = 1'b0;
    wire  y;
    not_cell dut (.a, .y);
    always @(y) if ($time >= 10) $display("a 变化之后 %0d ns，y 才变", $time - 10);
    initial #10 a = 1'b1;
endmodule

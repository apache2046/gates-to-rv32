// @title 带参数的宏：默认参数、拼接名字、变成字符串
// @kind  design
`ifndef ONLY_TB
`define FF(q, d, r = rst, z = '0) always_ff @(posedge clk) if (r) q <= z; else q <= d;
`define REG(name) name``_q
module dut (input logic clk, rst, input logic [3:0] a, output logic [3:0] y1, y2);
    logic [3:0] a_q, b_q;
    `FF(`REG(a), a)
    `FF(`REG(b), a, rst, 4'd9)
    assign y1 = a_q;
    assign y2 = b_q;
endmodule
`endif

`ifndef ONLY_DUT
`define STR(x) `"x`"
module tb;
    `include "check.svh"
    logic clk = 0, rst = 1;
    logic [3:0] a = 4'd5, y1, y2;
    dut u (.clk(clk), .rst(rst), .a(a), .y1(y1), .y2(y2));
    always #5 clk = ~clk;
    initial begin
        @(negedge clk) `CHECK(y1, 4'd0) `CHECK(y2, 4'd9)
        rst = 0;
        @(negedge clk) `CHECK(y1, 4'd5) `CHECK(y2, 4'd5)
        `CHECKS(`STR(abc), "abc")
        `DONE
    end
endmodule
`endif

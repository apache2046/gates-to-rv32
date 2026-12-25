// @title 类型参数 parameter type T
// @kind  design
`ifndef ONLY_TB
module delay1 #(parameter type T = logic [7:0]) (input logic clk, input T d, output T q);
    always_ff @(posedge clk) q <= d;
endmodule

module dut (input logic clk, input logic [11:0] d, output logic [11:0] q, output logic [7:0] q8);
    typedef struct packed { logic [3:0] tag; logic [7:0] data; } pair_t;
    pair_t p;
    delay1 #(.T(pair_t)) u0 (.clk(clk), .d(pair_t'(d)), .q(p));
    delay1               u1 (.clk(clk), .d(d[7:0]), .q(q8));
    assign q = {p.data, p.tag};                      // 换个次序输出，证明字段没有丢
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic clk = 0;
    logic [11:0] d = 12'hA5C, q;
    logic [7:0]  q8;
    dut u (.clk(clk), .d(d), .q(q), .q8(q8));
    initial begin
        #5 clk = 1;
        #1 `CHECK(q, 12'h5CA) `CHECK(q8, 8'h5C)
        `DONE
    end
endmodule
`endif

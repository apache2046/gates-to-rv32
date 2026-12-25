// @title 枚举和 ? : 连用：state <= rst ? S0 : next
// @kind  design
`ifndef ONLY_TB
module dut (input logic clk, rst, x, output logic [1:0] s);
    typedef enum logic [1:0] {S0, S1, S2} state_t;
    state_t state, next;
    always_ff @(posedge clk) state <= rst ? S0 : next;       // 两个分支都是 state_t，结果也该是 state_t
    always_comb next = x ? S2 : S1;
    assign s = state;
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic clk = 0, rst = 1, x = 0;
    logic [1:0] s;
    dut u (.clk(clk), .rst(rst), .x(x), .s(s));
    always #5 clk = ~clk;
    initial begin
        #12 `CHECK(s, 2'd0)
        rst = 0;
        #10 `CHECK(s, 2'd1)
        x = 1;
        #10 `CHECK(s, 2'd2)
        `DONE
    end
endmodule
`endif

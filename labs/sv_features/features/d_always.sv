// @title always_comb、always_ff、always_latch 三种过程块
// @kind  design
`ifndef ONLY_TB
module dut (
    input  logic       clk, rst, en,
    input  logic [7:0] d,
    output logic [7:0] q, inv, held
);
    always_ff @(posedge clk)
        if (rst)     q <= '0;
        else if (en) q <= d;

    always_comb inv = ~q;

    always_latch if (en) held = d;
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic clk = 0, rst = 1, en = 0;
    logic [7:0] d = 8'h11, q, inv, held;
    dut u (.clk(clk), .rst(rst), .en(en), .d(d), .q(q), .inv(inv), .held(held));
    always #5 clk = ~clk;
    initial begin
        #12 `CHECK(q, 8'h00) `CHECK(inv, 8'hFF)
        rst = 0; en = 1; d = 8'h3C;
        #1  `CHECK(held, 8'h3C)                      // 锁存器透明，不等时钟
        #9  `CHECK(q, 8'h3C) `CHECK(inv, 8'hC3)
        en = 0; d = 8'h55;
        #10 `CHECK(q, 8'h3C) `CHECK(held, 8'h3C)     // 两个都不变
        `DONE
    end
endmodule
`endif

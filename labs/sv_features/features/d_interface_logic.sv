// @title interface 里面写逻辑（assign、函数）
// @kind  design
`ifndef ONLY_TB
interface hs_if;
    logic valid, ready, fire;
    assign fire = valid && ready;                    // 接口自己算出“握手成功”
    modport mon (input fire);
endinterface

module counter (hs_if.mon h, input logic clk, rst, output logic [3:0] n);
    always_ff @(posedge clk)
        if (rst)         n <= '0;
        else if (h.fire) n <= n + 4'd1;
endmodule

module dut (input logic clk, rst, v, r, output logic [3:0] n);
    hs_if h ();
    assign h.valid = v;
    assign h.ready = r;
    counter c (.h(h), .clk(clk), .rst(rst), .n(n));
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic clk = 0, rst = 1, v = 0, r = 0;
    logic [3:0] n;
    dut u (.clk(clk), .rst(rst), .v(v), .r(r), .n(n));
    always #5 clk = ~clk;
    initial begin
        @(negedge clk) rst = 0; v = 1;
        @(negedge clk) `CHECK(n, 4'd0)
        r = 1;
        repeat (3) @(negedge clk);
        `CHECK(n, 4'd3)
        `DONE
    end
endmodule
`endif

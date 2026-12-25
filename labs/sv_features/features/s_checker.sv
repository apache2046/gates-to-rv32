// @title checker … endchecker：打包好的一组断言
checker hold_chk (input logic clk, valid, ready);
    default clocking @(posedge clk); endclocking
    p_hold: assert property (valid && !ready |=> valid) else tb.fails++;
endchecker

module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] V = 16'b0111_0011_0000_0000;
    localparam logic [0:15] R = 16'b0001_0000_0000_0000;
    logic v, r;
    int   fails = 0;
    assign v = V[cyc];
    assign r = R[cyc];
    hold_chk c (.clk(clk), .valid(v), .ready(r));
    initial begin
        #158 `CHECK(fails, 1)                        // 7 还没被收下，8 就撤了
        `DONE
    end
endmodule

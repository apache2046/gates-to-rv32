// @title default clocking 与 default disable iff：断言里不再重复写时钟和复位
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0100_0010_0000_0000;
    logic a, b = 0, rst = 1;
    int   fails = 0;
    assign a = A[cyc];
    default clocking @(posedge clk); endclocking
    default disable iff (rst);
    p: assert property (a |=> b) else fails++;
    initial begin
        #38 rst = 0;
        #120 `CHECK(fails, 1)
        `DONE
    end
endmodule

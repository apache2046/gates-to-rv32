// @title s_eventually [m:n]：限期之内一定要发生
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0100_0000_1000_0000;
    localparam logic [0:15] B = 16'b0000_1000_0000_0000;
    logic a, b;
    int   fails = 0;
    assign a = A[cyc];
    assign b = B[cyc];
    p: assert property (@(posedge clk) a |-> s_eventually [1:4] b) else fails++;
    initial begin
        #158 `CHECK(fails, 1)
        `DONE
    end
endmodule

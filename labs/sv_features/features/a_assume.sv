// @title assume property：仿真时和 assert 一样检查
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0100_0100_0000_0000;
    localparam logic [0:15] B = 16'b0100_0010_0000_0000;
    logic a, b;
    int   fails = 0;
    assign a = A[cyc];
    assign b = B[cyc];
    p: assume property (@(posedge clk) a |-> b) else fails++;
    initial begin
        #158 `CHECK(fails, 1)
        `DONE
    end
endmodule

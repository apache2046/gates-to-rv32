// @title ##n：隔 n 拍
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0100_0100_0000_0000;
    localparam logic [0:15] B = 16'b0001_0000_1000_0000;
    logic a, b;
    int   fails = 0, hits = 0;
    assign a = A[cyc];
    assign b = B[cyc];
    p: assert property (@(posedge clk) a |-> ##2 b) else fails++;
    c: cover  property (@(posedge clk) a ##3 b) hits++;
    initial begin
        #158 `CHECK(fails, 1) `CHECK(hits, 1)        // 1→3 对，5→7 不对；5→8 隔 3 拍
        `DONE
    end
endmodule

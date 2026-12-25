// @title 前件有几个匹配，就要查几次后件
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0100_0000_1000_0000;
    localparam logic [0:15] B = 16'b0011_0000_0110_0000;
    localparam logic [0:15] C = 16'b0010_0000_0110_0000;
    logic a, b, c;
    int   fails = 0;
    assign a = A[cyc];
    assign b = B[cyc];
    assign c = C[cyc];
    p: assert property (@(posedge clk) (a ##[1:3] b) |-> c) else fails++;
    initial begin
        #158 `CHECK(fails, 1)                        // 1 起头：b 在 2、3 各匹配一次，3 的时候没有 c；8 起头：两次都有 c
        `DONE
    end
endmodule

// @title first_match：前件只认第一个匹配
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0100_0000_1000_0000;
    localparam logic [0:15] B = 16'b0011_0000_0100_0000;
    localparam logic [0:15] C = 16'b0010_0000_0000_0000;
    logic a, b, c;
    int   fails = 0;
    assign a = A[cyc];
    assign b = B[cyc];
    assign c = C[cyc];
    p: assert property (@(posedge clk) first_match(a ##[1:3] b) |-> c) else fails++;
    initial begin
        #158 `CHECK(fails, 1)                        // 1 起头：只看 2 那一次，c 成立；8 起头：第一次匹配在 9，没有 c
        `DONE
    end
endmodule

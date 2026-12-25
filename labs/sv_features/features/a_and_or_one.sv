// @title and、or 的两边都只有一拍：b or c、b and c
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0100_1000_1000_0000;
    localparam logic [0:15] B = 16'b0010_0100_0000_0000;
    localparam logic [0:15] C = 16'b0010_0000_0000_0000;
    logic a, b, c;
    int   f1 = 0, f2 = 0;
    assign a = A[cyc];
    assign b = B[cyc];
    assign c = C[cyc];
    p1: assert property (@(posedge clk) a |=> b or c) else f1++;
    p2: assert property (@(posedge clk) a |=> b and c) else f2++;
    initial begin
        #158 `CHECK(f1, 1) `CHECK(f2, 2)             // 2：两个都有；5：只有 b；9：都没有
        `DONE
    end
endmodule

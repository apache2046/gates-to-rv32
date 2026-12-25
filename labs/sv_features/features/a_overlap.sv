// @title 并发断言 |->：同一拍就要成立
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0100_0100_0000_0000;
    localparam logic [0:15] B = 16'b0100_0010_0000_0000;
    logic a, b;
    int   fails = 0;
    assign a = A[cyc];
    assign b = B[cyc];
    p: assert property (@(posedge clk) a |-> b) else fails++;
    initial begin
        #158 `CHECK(fails, 1)                        // 第 5 拍
        `DONE
    end
endmodule

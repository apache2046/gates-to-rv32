// @title ##[m:n] 与 ##[1:$]：隔几拍都行
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0100_0010_0000_0000;
    localparam logic [0:15] B = 16'b0000_1000_0010_0000;
    logic a, b;
    int   fails = 0, hits = 0;
    assign a = A[cyc];
    assign b = B[cyc];
    p: assert property (@(posedge clk) a |-> ##[1:3] b) else fails++;
    c: cover  property (@(posedge clk) a ##[1:$] b) hits++;
    initial begin
        #158 `CHECK(fails, 1)                        // 1→4 在 3 拍内；6→10 超了
        `CHECK(hits, 2)                              // 不限拍数：两次都等到
        `DONE
    end
endmodule

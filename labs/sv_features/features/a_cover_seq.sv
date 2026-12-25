// @title cover property 与 cover sequence：算几次
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0100_0000_0000_0000;
    localparam logic [0:15] B = 16'b0011_0000_0000_0000;
    logic a, b;
    int   np = 0, ns = 0;
    assign a = A[cyc];
    assign b = B[cyc];
    c1: cover property (@(posedge clk) a ##[1:2] b) np++;    // 一次起头最多算一次
    c2: cover sequence (@(posedge clk) a ##[1:2] b) ns++;    // 每个匹配都算
    initial begin
        #158 `CHECK(np, 1) `CHECK(ns, 2)
        `DONE
    end
endmodule

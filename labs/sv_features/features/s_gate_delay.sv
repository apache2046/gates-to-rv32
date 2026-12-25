// @title 带延迟的连续赋值 assign #3：比延迟还窄的脉冲过不去
module tb;
    `include "check.svh"
    logic a = 0;
    wire  y;
    int   edges = 0;
    assign #3 y = a;
    always @(posedge y) edges++;
    initial begin
        #10 a = 1;                                   // 宽 5：过得去
        #5  a = 0;
        #10 a = 1;                                   // 宽 1：被吃掉
        #1  a = 0;
        #10 `CHECK(edges, 1)
        `DONE
    end
endmodule

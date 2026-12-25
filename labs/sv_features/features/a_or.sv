// @title 两个序列 or：有一个匹配就行，长短可以不同
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] S = 16'b0100_0000_1000_1000;
    localparam logic [0:15] X = 16'b0010_0000_0100_0000;
    localparam logic [0:15] Y = 16'b0000_1000_0000_0000;
    logic s, x, y;
    int   fails = 0;
    assign s = S[cyc];
    assign x = X[cyc];
    assign y = Y[cyc];
    p: assert property (@(posedge clk) s |-> (##1 x) or (##3 y)) else fails++;
    initial begin
        #158 `CHECK(fails, 1)                        // 12 起头：两样都没有
        `DONE
    end
endmodule

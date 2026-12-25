// @title [=n]：出现 n 次，之后允许再空几拍
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] S = 16'b0100_0000_0100_0000;
    localparam logic [0:15] B = 16'b0001_0100_0011_1000;
    localparam logic [0:15] D = 16'b0000_0000_1000_0100;
    logic s, b, d;
    int   fails = 0;
    assign s = S[cyc];
    assign b = B[cyc];
    assign d = D[cyc];
    p: assert property (@(posedge clk) s |=> b [=2] ##1 d) else fails++;
    initial begin
        #158 `CHECK(fails, 1)                        // 第一次：3、5 两个 b，8 来 d，可以；第二次 d 之前有 3 个 b
        `DONE
    end
endmodule

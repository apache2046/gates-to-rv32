// @title 跨两个时钟的断言
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0100_0100_0000_0000;
    logic a, b = 0, clk2 = 0;
    int   fails = 0;
    assign a = A[cyc];
    initial forever #7 clk2 = ~clk2;                 // 上升沿在 7、21、35、49、63 …
    p: assert property (@(posedge clk) a |=> @(posedge clk2) b) else fails++;
    initial begin
        #18 b = 1;                                   // 第 1 拍（15）之后的 clk2 沿是 21：有 b
        #6  b = 0;                                   // 第 5 拍（55）之后是 63：没有
        #134 `CHECK(fails, 1)
        `DONE
    end
endmodule

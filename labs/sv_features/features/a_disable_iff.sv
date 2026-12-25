// @title disable iff：复位期间不查，两个时钟沿之间来的复位也算
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0100_0010_0100_0000;
    logic a, b = 0, rst = 1;
    int   fails = 0;
    assign a = A[cyc];
    p: assert property (@(posedge clk) disable iff (rst) a |=> b) else fails++;
    initial begin
        #38 rst = 0;                                 // 第 1 拍的 a 在复位里：不查
        #59 rst = 1;                                 // 97：第 9 拍（95）的 a 已经开始等，这时来一个很窄的复位
        #2  rst = 0;                                 // 99：下一个沿（105）之前就撤了
        #59 `CHECK(fails, 1)                         // 只有第 6 拍的 a 算失败
        `DONE
    end
endmodule

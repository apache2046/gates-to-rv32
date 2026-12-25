// @title intersect：两段同时开始、同时结束
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] S = 16'b0100_0000_1000_0000;
    localparam logic [0:15] A = 16'b0111_0000_1100_0000;
    localparam logic [0:15] B = 16'b0000_1000_0010_0000;
    logic s, a, b;
    int   fails = 0;
    assign s = S[cyc];
    assign a = A[cyc];
    assign b = B[cyc];
    p: assert property (@(posedge clk) s |-> (a[*1:5] ##1 b) intersect (1'b1 ##3 1'b1)) else fails++;
    initial begin
        #158 `CHECK(fails, 1)                        // 第一次总长正好 3 拍；第二次 2 拍就结束了
        `DONE
    end
endmodule

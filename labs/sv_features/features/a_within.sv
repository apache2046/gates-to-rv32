// @title within：一段包在另一段里面
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] S = 16'b0100_0000_1000_0000;
    localparam logic [0:15] X = 16'b0001_0000_0000_1000;
    localparam logic [0:15] Y = 16'b0000_1000_0000_0100;
    logic s, x, y;
    int   fails = 0;
    assign s = S[cyc];
    assign x = X[cyc];
    assign y = Y[cyc];
    p: assert property (@(posedge clk) s |-> (x ##1 y) within (1'b1 [*5])) else fails++;
    initial begin
        #158 `CHECK(fails, 1)                        // 窗口 1–5 里有 3、4；窗口 8–12 里 y 晚了一拍
        `DONE
    end
endmodule

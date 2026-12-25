// @title [->n] 在前件里：s ##1 b[->2] |=> d
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] S = 16'b0100_0000_0100_0000;
    localparam logic [0:15] B = 16'b0001_0010_0010_1000;
    localparam logic [0:15] D = 16'b0000_0001_0000_0010;
    logic s, b, d;
    int   fails = 0;
    assign s = S[cyc];
    assign b = B[cyc];
    assign d = D[cyc];
    p: assert property (@(posedge clk) s ##1 b[->2] |=> d) else fails++;
    initial begin
        #158 `CHECK(fails, 1)                        // 9 起头：10、12 两个 b，13 没有 d
        `DONE
    end
endmodule

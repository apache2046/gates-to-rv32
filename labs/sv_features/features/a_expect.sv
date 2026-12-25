// @title expect：过程里停下来等一个性质
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0100_0000_0000_0000;
    localparam logic [0:15] B = 16'b0010_0000_0000_0000;
    logic a, b;
    int   ok = 0, bad = 0;
    assign a = A[cyc];
    assign b = B[cyc];
    initial begin
        @(negedge clk);                              // 第 1 拍之前
        expect (@(posedge clk) a ##1 b) ok++; else bad++;
        `CHECK(ok, 1) `CHECK($time, 64'd25)          // 停到第 2 拍
        expect (@(posedge clk) a ##1 b) ok++; else bad++;
        `CHECK(bad, 1) `CHECK($time, 64'd35)
        `DONE
    end
endmodule

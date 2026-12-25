// @title 把序列当事件等：@(序列)
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0010_0100_0000_0000;
    localparam logic [0:15] B = 16'b0000_0010_0000_0000;
    logic a, b;
    assign a = A[cyc];
    assign b = B[cyc];
    sequence s_ab;
        @(posedge clk) a ##1 b;
    endsequence
    initial begin
        @(s_ab);
        `CHECK($time, 64'd65)                        // 第 5、6 拍
        `DONE
    end
    initial #158 begin $display("FAIL  没有等到"); $finish; end
endmodule

// @title not (…)：三拍或更长的一串
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0100_0100_0010_0000;
    localparam logic [0:15] B = 16'b0010_0010_0000_0000;
    localparam logic [0:15] C = 16'b0000_0001_0000_0000;
    logic a, b, c;
    int   fails = 0;
    assign a = A[cyc];
    assign b = B[cyc];
    assign c = C[cyc];
    p: assert property (@(posedge clk) not (a ##1 b ##1 c)) else fails++;
    initial begin
        #158 `CHECK(fails, 1)                        // 只有 5、6、7 凑成了一串
        `DONE
    end
endmodule

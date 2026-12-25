// @title throughout (##n …)：后面几拍一直成立，次数写死
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0100_0000_1000_0000;
    localparam logic [0:15] B = 16'b0111_1000_1101_0000;
    localparam logic [0:15] C = 16'b0000_1000_0001_0000;
    logic a, b, c;
    int   fails = 0;
    assign a = A[cyc];
    assign b = B[cyc];
    assign c = C[cyc];
    p: assert property (@(posedge clk) a |-> b throughout (##3 c)) else fails++;
    initial begin
        #158 `CHECK(fails, 1)                        // 1 起头：b 从 1 到 4 都在；8 起头：b 在 10 断了一拍
        `DONE
    end
endmodule

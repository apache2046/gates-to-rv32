// @title [*n]：连续 n 拍
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0111_0011_0011_1100;        // 连着 3 拍、2 拍、4 拍
    logic a;
    int   fails = 0;
    assign a = A[cyc];
    p: assert property (@(posedge clk) $rose(a) |-> a[*3]) else fails++;
    initial begin
        #158 `CHECK(fails, 1)                        // 只有 2 拍的那一段不够
        `DONE
    end
endmodule

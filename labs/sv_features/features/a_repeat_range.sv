// @title [*m:n]：连续 m 到 n 拍，后面还接着别的
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0111_0011_0011_1100;        // 连着 3 拍、2 拍、4 拍
    logic a;
    int   fails = 0;
    assign a = A[cyc];
    p: assert property (@(posedge clk) $rose(a) |-> a[*2:3] ##1 !a) else fails++;
    initial begin
        #158 `CHECK(fails, 1)                        // 只有 4 拍的那一段超过 3
        `DONE
    end
endmodule

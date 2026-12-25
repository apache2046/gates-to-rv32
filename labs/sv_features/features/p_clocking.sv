// @title clocking 块：在时钟沿之前采样，沿之后一点驱动
module tb;
    `include "check.svh"
    logic clk = 0;
    logic [7:0] q = 0, d;
    always #5 clk = ~clk;                            // 上升沿在 5、15、25 …
    always @(posedge clk) q <= q + 8'd1;             // 被测电路
    clocking cb @(posedge clk);
        default input #1step output #2;
        input  q;
        output d;
    endclocking
    initial begin
        d = 8'hAA;
        @(cb);                                       // 5：采到的是沿之前的 0
        `CHECK(cb.q, 8'd0)
        cb.d <= 8'h55;
        #1 `CHECK(d, 8'hAA) `CHECK(q, 8'd1)          // 6：还没有驱动出去；q 本身已经是 1
        #2 `CHECK(d, 8'h55)                          // 8：7 的时候换的
        repeat (2) @(cb);
        `CHECK($time, 64'd25) `CHECK(cb.q, 8'd2)
        `DONE
    end
endmodule

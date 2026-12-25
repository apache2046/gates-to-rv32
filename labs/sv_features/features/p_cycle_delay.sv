// @title ##n：等 n 个时钟（默认 clocking），等到时采样值已经更新
module tb;
    `include "check.svh"
    logic clk = 0;
    logic [7:0] q = 0;
    always #5 clk = ~clk;
    always @(posedge clk) q <= q + 8'd1;
    clocking cb @(posedge clk);
        input q;
    endclocking
    default clocking cb;
    initial begin
        @(cb);                                       // 5
        ##2;                                         // 25
        `CHECK($time, 64'd25)
        `CHECK(cb.q, 8'd2)                           // 和 repeat (2) @(cb) 一样，应当采到 2
        `DONE
    end
endmodule

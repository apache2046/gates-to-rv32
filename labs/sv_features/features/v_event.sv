// @title covergroup cg @(posedge clk)：每个时钟沿自动采样
module tb;
    `include "check.svh"
    logic clk = 0;
    logic [1:0] x = 0;
    always #5 clk = ~clk;                            // 上升沿在 5、15、25 …
    covergroup cg @(posedge clk);
        coverpoint x;
    endgroup
    cg c = new;
    initial begin
        #7  x = 1;                                   // 5 采到 0
        #10 x = 2;                                   // 15 采到 1
        #1  x = 3;                                   // 2 只活了 1 个时间单位，没有沿采到它
        #10 `CHECK(int'(c.get_inst_coverage() * 100), 7500)
        `DONE
    end
endmodule

// @title @(posedge clk iff en)：只认条件成立时的那个沿
module tb;
    `include "check.svh"
    logic clk = 0, en = 0;
    int n = 0;
    always #5 clk = ~clk;                            // 上升沿在 5、15、25、35 …
    always @(posedge clk iff en) n++;
    initial begin
        #22 en = 1;
        #10 en = 0;                                  // 只罩住 25 这一个沿
        #30 `CHECK(n, 1)
        `DONE
    end
endmodule

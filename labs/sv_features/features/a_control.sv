// @title $assertoff 与 $asserton：运行中关掉、打开断言
module tb;
    `include "check.svh"
    `include "clock.svh"
    int fails = 0;
    p: assert property (@(posedge clk) 1'b0) else fails++;   // 每拍都失败
    initial begin
        #28 `CHECK(fails, 3)
        $assertoff;
        #50 `CHECK(fails, 3)
        $asserton;
        #20 `CHECK(fails, 5)
        `DONE
    end
endmodule

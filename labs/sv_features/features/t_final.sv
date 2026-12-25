// @title final 块：仿真结束时做最后的检查
module tb;
    `include "check.svh"
    int n = 0;
    initial begin
        #10 n = 3;
        $finish;
    end
    final begin
        `CHECK(n, 3)
        if (errors == 0) $display("PASS");
    end
endmodule

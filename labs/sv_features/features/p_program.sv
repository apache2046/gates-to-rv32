// @title program 块：测试代码排在设计更新之后运行
module counter (input logic clk, output int q);
    initial q = 0;
    always @(posedge clk) q <= q + 1;
endmodule

program test (input logic clk, input int q, output int seen);
    initial begin
        @(posedge clk);
        seen = q;                                    // program 在本时刻的末尾才跑：看到更新后的 1
        #1;
    end
endprogram

module tb;
    `include "check.svh"
    logic clk = 0;
    int q, seen, seen_mod = -1;
    counter u (.clk(clk), .q(q));
    test    t (.clk(clk), .q(q), .seen(seen));
    initial begin
        @(posedge clk);
        seen_mod = q;                                // module 里同样的写法：看到更新前的 0
    end
    initial #5 clk = 1;
    final begin                                      // program 的 initial 全部结束，仿真就结束
        `CHECK(seen_mod, 0) `CHECK(seen, 1)
        if (errors == 0) $display("PASS");
    end
    initial #20 $finish;
endmodule

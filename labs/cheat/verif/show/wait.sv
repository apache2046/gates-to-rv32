// 等：每一种写法几时往下走。时钟沿在 5、15、25 …… ns；done 在 32 ns 变成 1，之后一直是 1
`timescale 1ns/1ps
`define T(what, why) $display("%s\t%0d ns\t%s", what, $time, why);
module show_wait;
    logic clk = 1'b0, done = 1'b0;
    int   lost = 0;
    always #5 clk = ~clk;
    initial #32 done = 1'b1;

    initial begin
        $display("#从 0 ns 开始，一句接着一句");
        #7;                       `T("#7", "过 7 ns")
        @(posedge clk);           `T("@(posedge clk)", "等到下一个上升沿")
        @(posedge clk);           `T("@(posedge clk)", "再写一遍，就是再下一个：人已经在沿上，不算这一个")
        @(negedge clk);           `T("@(negedge clk)", "等到下一个下降沿")
        repeat (2) @(posedge clk);`T("repeat (2) @(posedge clk)", "等两个上升沿")
        wait (done);              `T("wait (done)", "done 在 32 ns 已经是 1，条件成立就不等")
        do @(posedge clk); while (!done);
                                  `T("do @(posedge clk); while (!done);", "一拍一拍地等，至少等一拍，停下来时正好在沿上")
        fork                                                    // @(posedge done) 等的是“变成 1”那一下
            @(posedge done);
            begin #100; lost = 1; end
        join_any
        disable fork;
        if (lost != 0) `T("@(posedge done)", "等不到：done 早就是 1 了，不会再有一次“变成 1”。这里靠 100 ns 的时限脱身")
        $finish(0);
    end
endmodule

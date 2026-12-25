// @title $past(x) 与 $past(x, 2)：前几拍的值
module tb;
    `include "check.svh"
    `include "clock.svh"
    int d, f1 = 0, f2 = 0;
    assign d = (cyc < 4) ? cyc : cyc + 5;            // 0 1 2 3 9 10 11 …：在第 4 拍跳了一下
    p1: assert property (@(posedge clk) cyc > 0 |-> d == $past(d) + 1) else f1++;
    p2: assert property (@(posedge clk) cyc > 1 |-> d == $past(d, 2) + 2) else f2++;
    initial begin
        #158 `CHECK(f1, 1) `CHECK(f2, 2)
        `DONE
    end
endmodule

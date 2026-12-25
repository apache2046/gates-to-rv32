// @title wait (条件)：条件已经成立就不停
module tb;
    `include "check.svh"
    int n = 0;
    initial repeat (5) #10 n++;
    initial begin
        wait (n == 3);
        `CHECK($time, 64'd30)
        wait (n >= 3);                               // 已经成立：不耗时间
        `CHECK($time, 64'd30)
        `DONE
    end
endmodule

// @title 赋值中间的延迟：y = #5 x 与 y <= #5 x
module tb;
    `include "check.svh"
    int x = 1, y = 0, z = 0;
    initial begin
        fork
            y = #5 x;                                // 现在取值，5 之后写进去
            #1 x = 2;
        join
        `CHECK(y, 1) `CHECK($time, 64'd5)
        z <= #5 x;                                   // 不等：语句立刻往下走
        `CHECK($time, 64'd5)
        x = 9;
        #4 `CHECK(z, 0)
        #2 `CHECK(z, 2)
        `DONE
    end
endmodule

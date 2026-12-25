// @title 实数 real：取整、数学函数
module tb;
    `include "check.svh"
    real x = 2.5, y;
    int  i;
    initial begin
        i = int'(x);  `CHECK(i, 3)                   // 四舍五入，一半时远离零
        i = $rtoi(x); `CHECK(i, 2)                   // 直接去掉小数
        y = $sqrt(2.0);
        `CHECK((y > 1.41421 && y < 1.41422), 1'b1)
        y = $pow(2.0, 10.0);
        `CHECK((y == 1024.0), 1'b1)
        i = $rtoi(100.0 * 1.0 / 3.0); `CHECK(i, 33)
        `CHECK($realtobits(1.0), 64'h3FF0_0000_0000_0000)
        `DONE
    end
endmodule

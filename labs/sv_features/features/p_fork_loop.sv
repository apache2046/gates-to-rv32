// @title 循环里放出几个进程：每一支要有自己的 automatic 变量
module tb;
    `include "check.svh"
    int sum = 0;
    initial begin
        for (int i = 1; i <= 3; i++) begin
            automatic int k = i;
            fork
                #(10 * k) sum += k;
            join_none
        end
        wait fork;
        `CHECK(sum, 6) `CHECK($time, 64'd30)
        `DONE
    end
endmodule

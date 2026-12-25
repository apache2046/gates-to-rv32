// @title fork … join_none 与 wait fork：放出去，过后再等齐
module tb;
    `include "check.svh"
    int sum = 0, seen = -1;
    initial begin
        fork
            #10 sum += 1;
            #20 sum += 2;
            seen = 7;
        join_none
        `CHECK(seen, -1)                             // 子进程要等父进程停下来才开始
        wait fork;
        `CHECK(seen, 7) `CHECK(sum, 3) `CHECK($time, 64'd20)
        `DONE
    end
endmodule

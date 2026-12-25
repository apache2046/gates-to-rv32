// @title 事件的 .triggered 与非阻塞触发 ->>
module tb;
    `include "check.svh"
    event e, f;
    int   late = 0, nb = 0;
    initial begin #10 wait (e.triggered) late = 1; end        // 和 -> 同一时刻，谁先谁后都不会错过
    initial begin @(f) nb = int'($time); end
    initial begin
        #10 -> e;
        ->> f;
        #5 `CHECK(late, 1) `CHECK(nb, 10)
        `CHECK(e.triggered, 1'b0)                    // 只在触发的那个时刻为真
        `DONE
    end
endmodule

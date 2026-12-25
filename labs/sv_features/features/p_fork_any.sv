// @title fork … join_any 与 disable fork：谁先完就往下走，其余的停掉
module tb;
    `include "check.svh"
    int  slow = 0;
    bit  timeout = 0;
    initial begin
        fork
            begin #50 slow = 1; end
            begin #20 timeout = 1; end
        join_any
        `CHECK($time, 64'd20) `CHECK(timeout, 1'b1)
        disable fork;                                // 停掉还在等的那一支
        #100 `CHECK(slow, 0)
        `DONE
    end
endmodule

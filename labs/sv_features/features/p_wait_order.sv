// @title wait_order：几个事件必须按次序发生
module tb;
    `include "check.svh"
    event a, b, c;
    bit good = 0, bad = 0;
    initial wait_order (a, b, c) good = 1; else good = 0;
    initial begin
        #20;
        wait_order (a, b, c) bad = 0; else bad = 1;
    end
    initial begin
        #1 -> a; #1 -> b; #1 -> c;
        #1 `CHECK(good, 1'b1)
        #20 -> a; #1 -> c;                           // 次序不对
        #1 `CHECK(bad, 1'b1)
        `DONE
    end
endmodule

// @title event：-> 触发，@ 等待
module tb;
    `include "check.svh"
    event e;
    int   got = 0, n = 0;
    initial begin @(e) got = int'($time); end
    always @(e) n++;
    initial begin
        #10 -> e;
        #10 -> e;
        #1 `CHECK(got, 10) `CHECK(n, 2)
        `DONE
    end
endmodule

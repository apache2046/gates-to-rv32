// @title 命令行参数：$value$plusargs、$test$plusargs
// @plus  +n=7 +name=abc +flag
module tb;
    `include "check.svh"
    int    n = 0;
    string name = "?";
    initial begin
        `CHECK(($value$plusargs("n=%d", n) != 0), 1'b1)
        `CHECK(($value$plusargs("name=%s", name) != 0), 1'b1)
        `CHECK(n, 7) `CHECKS(name, "abc")
        `CHECK(($test$plusargs("flag") != 0), 1'b1)
        `CHECK(($test$plusargs("nothing") != 0), 1'b0)
        `DONE
    end
endmodule

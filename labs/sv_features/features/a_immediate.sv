// @title 立即断言 assert (…)：走到这一句就检查
module tb;
    `include "check.svh"
    int ok = 0, bad = 0;
    initial begin
        for (int i = 0; i < 5; i++)
            a_small: assert (i < 3) ok++; else bad++;
        `CHECK(ok, 3) `CHECK(bad, 2)
        `DONE
    end
endmodule

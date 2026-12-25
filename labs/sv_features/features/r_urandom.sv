// @title $urandom_range：两头都取得到
module tb;
    `include "check.svh"
    int unsigned x;
    int lo = 0, hi = 0, bad = 0;
    initial begin
        repeat (500) begin
            x = $urandom_range(9, 4);                // 两头都包含
            if (x < 4 || x > 9) bad++;
            if (x == 4) lo++;
            if (x == 9) hi++;
        end
        `CHECK(bad, 0) `CHECK((lo > 30), 1'b1) `CHECK((hi > 30), 1'b1)
        `DONE
    end
endmodule

// @title unique { … }：互不相同
module tb;
    `include "check.svh"
    class four;
        rand bit [2:0] a, b, c, d;
        constraint u { unique {a, b, c, d}; }
    endclass
    four f;
    int       bad = 0;
    bit [7:0] seen = 0;
    initial begin
        f = new;
        repeat (100) begin
            if (!f.randomize()) bad++;
            if (f.a == f.b || f.a == f.c || f.a == f.d || f.b == f.c || f.b == f.d || f.c == f.d) bad++;
            seen[f.a] = 1'b1;
        end
        `CHECK(bad, 0) `CHECK(seen, 8'hFF)           // a 的八种取值都出现过
        `DONE
    end
endmodule

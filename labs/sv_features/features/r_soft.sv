// @title soft：可以被推翻的约束
module tb;
    `include "check.svh"
    class pkt;
        rand bit [7:0] len;
        constraint c { soft len == 8; len < 100; }
    endclass
    pkt p;
    initial begin
        p = new;
        `CHECK((p.randomize() != 0), 1'b1) `CHECK(p.len, 8'd8)
        `CHECK((p.randomize() with { len > 50; } != 0), 1'b1)
        `CHECK((p.len > 50 && p.len < 100), 1'b1)
        `DONE
    end
endmodule

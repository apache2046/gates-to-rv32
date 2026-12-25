// @title randomize() with { … }：临时加约束；local::
module tb;
    `include "check.svh"
    class pkt;
        rand bit [7:0] a, b;
        constraint c { a < 100; }
    endclass
    pkt p;
    int        bad = 0;
    bit [7:0]  a = 8'd42;                            // 和成员同名的外部变量
    bit [15:0] seen = 0;
    initial begin
        p = new;
        repeat (100) begin
            if (!p.randomize() with { a > 90; b == a + 1; }) bad++;
            if (!(p.a > 90 && p.a < 100 && p.b == p.a + 1)) bad++;
            seen[p.a[3:0]] = 1'b1;                   // 91 到 99
        end
        if (!p.randomize() with { b == local::a; }) bad++;
        `CHECK(p.b, 8'd42) `CHECK(bad, 0) `CHECK($countones(seen), 9)
        `DONE
    end
endmodule

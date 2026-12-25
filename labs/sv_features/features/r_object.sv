// @title 对象里的 rand 对象：一起求解，约束可以跨对象
module tb;
    `include "check.svh"
    class hdr;
        rand bit [7:0] len;
        constraint c { len > 0; }
    endclass
    class frame;
        rand hdr       h = new;
        rand bit [7:0] total;
        constraint c { total == h.len + 4; h.len < 20; }
    endclass
    frame f;
    int       bad = 0;
    bit [31:0] seen = 0;                             // 抽到过哪些长度
    initial begin
        f = new;
        repeat (100) begin
            if (!f.randomize()) bad++;
            if (f.total != f.h.len + 4 || f.h.len == 0 || f.h.len >= 20) bad++;
            seen[f.h.len[4:0]] = 1'b1;
        end
        `CHECK(bad, 0) `CHECK(($countones(seen) > 12), 1'b1)             // 19 种长度，100 次应当见到大半
        `DONE
    end
endmodule

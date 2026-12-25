// @title 约束里用 sum()：几段长度加起来正好是 64
module tb;
    `include "check.svh"
    class split;
        rand bit [7:0] part [4];
        constraint c { part.sum() with (int'(item)) == 64; foreach (part[i]) part[i] > 0; }
    endclass
    split s;
    int        bad = 0, total;
    bit [63:0] seen = 0;
    initial begin
        s = new;
        repeat (40) begin
            if (!s.randomize()) bad++;
            total = 0;
            foreach (s.part[i]) begin
                total += int'(s.part[i]);
                if (s.part[i] == 0) bad++;
            end
            if (total != 64) bad++;
            seen[s.part[0][5:0]] = 1'b1;
        end
        `CHECK(bad, 0) `CHECK(($countones(seen) > 10), 1'b1)             // 第一段的长度不总是同一个
        `DONE
    end
endmodule

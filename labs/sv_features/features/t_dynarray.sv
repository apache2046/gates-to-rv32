// @title 动态数组 []：new[n]、扩容、delete
module tb;
    `include "check.svh"
    int d [];
    initial begin
        `CHECK(d.size(), 0)
        d = new [3];
        foreach (d[i]) d[i] = 10 * i;
        d = new [5] (d);                             // 扩到 5 个，原来的内容保留
        d[4] = 7;
        `CHECK(d.size(), 5)
        `CHECK(d[2], 20) `CHECK(d[3], 0) `CHECK(d[4], 7)
        d = '{1, 2};
        `CHECK(d.size(), 2)
        d.delete();
        `CHECK(d.size(), 0)
        `DONE
    end
endmodule

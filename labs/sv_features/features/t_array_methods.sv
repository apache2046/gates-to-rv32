// @title 数组方法：sum、find with、sort、unique、min、max
module tb;
    `include "check.svh"
    int a [6] = '{3, 9, 3, 7, 1, 9};
    int q [$], idx [$];
    initial begin
        `CHECK(a.sum(), 32)
        `CHECK(a.sum() with (item > 5 ? 1 : 0), 3)   // 大于 5 的有几个
        q = a.find() with (item > 5);
        `CHECK(q.size(), 3) `CHECK(q[1], 7)
        idx = a.find_first_index(x) with (x == 7);
        `CHECK(idx[0], 3)
        q = a.min(); `CHECK(q[0], 1)
        q = a.max(); `CHECK(q[0], 9)
        q = a.unique();
        `CHECK(q.size(), 4)
        q.sort();
        `CHECK(q[0], 1) `CHECK(q[3], 9)
        q.rsort();
        `CHECK(q[0], 9)
        a.reverse();
        `CHECK(a[1], 1)
        `DONE
    end
endmodule

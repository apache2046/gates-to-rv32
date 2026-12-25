// @title 队列的切片 q[1:$] 与拼接 {q, x}
module tb;
    `include "check.svh"
    int q [$] = '{10, 15, 30};
    int r [$];
    initial begin
        r = q[1:$];
        `CHECK(r.size(), 2) `CHECK(r[0], 15)
        q = {q, 99};
        `CHECK(q.size(), 4) `CHECK(q[3], 99)
        q = {5, q};
        `CHECK(q[0], 5)
        `DONE
    end
endmodule

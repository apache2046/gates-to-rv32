// @title 有上限的队列 [$:3]：超过上限的元素被丢掉
module tb;
    `include "check.svh"
    int q [$:3];                                     // 最大下标 3，也就是最多 4 个
    initial begin
        for (int i = 0; i < 6; i++) q.push_back(i);
        `CHECK(q.size(), 4)
        `CHECK(q[0], 0) `CHECK(q[3], 3)
        `DONE
    end
endmodule

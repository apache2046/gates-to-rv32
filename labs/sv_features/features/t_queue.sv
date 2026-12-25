// @title 队列 [$]：push、pop、insert、delete、size
module tb;
    `include "check.svh"
    int q [$] = '{10, 20, 30};
    int x;
    initial begin
        q.push_back(40);
        q.push_front(5);                             // 5 10 20 30 40
        `CHECK(q.size(), 5)
        x = q.pop_front(); `CHECK(x, 5)
        x = q.pop_back();  `CHECK(x, 40)             // 10 20 30
        q.insert(1, 15);                             // 10 15 20 30
        q.delete(2);                                 // 10 15 30
        `CHECK(q[0], 10) `CHECK(q[1], 15) `CHECK(q[$], 30)
        q.delete();
        `CHECK(q.size(), 0)
        `DONE
    end
endmodule

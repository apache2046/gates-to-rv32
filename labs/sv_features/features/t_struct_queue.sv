// @title 结构体的队列：一个元素里装着几样东西
module tb;
    `include "check.svh"
    typedef struct {
        int    addr;
        string op;
    } item_t;
    item_t q [$];
    item_t t;
    initial begin
        q.push_back('{addr: 4, op: "read"});
        q.push_back('{addr: 8, op: "write"});
        t = q.pop_front();
        `CHECK(t.addr, 4) `CHECKS(t.op, "read")
        `CHECK(q[0].addr, 8) `CHECKS(q[0].op, "write")
        `DONE
    end
endmodule

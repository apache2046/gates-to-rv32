// @title 关联数组：用整数或字符串当下标
module tb;
    `include "check.svh"
    int mem [int];                                   // 只存写过的地址，适合当“很大的内存”
    int n   [string];
    int k, sum;
    string s;
    initial begin
        mem[32'h1000_0000] = 11;
        mem[4]             = 22;
        mem[8]             = 33;
        `CHECK(mem.num(), 3)
        `CHECK(mem.exists(4), 1) `CHECK(mem.exists(5), 0)
        void'(mem.first(k)); `CHECK(k, 4)            // 按下标从小到大
        void'(mem.next(k));  `CHECK(k, 8)
        mem.delete(4);
        `CHECK(mem.num(), 2)
        foreach (mem[i]) sum += mem[i];
        `CHECK(sum, 44)
        n["add"]++;
        n["sub"]++;
        n["add"]++;
        `CHECK(n["add"], 2) `CHECK(n["sub"], 1)
        void'(n.first(s)); `CHECKS(s, "add")
        `DONE
    end
endmodule

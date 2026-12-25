// @title rand 与 randomize()：没有约束时均匀地取遍所有值
module tb;
    `include "check.svh"
    class item;
        rand bit [2:0] x;
        int            y = 5;                        // 没写 rand：不动
    endclass
    item it;
    int  n [8] = '{0, 0, 0, 0, 0, 0, 0, 0};
    int  low = 0;
    initial begin
        it = new;
        repeat (800) begin
            if (!it.randomize()) errors++;
            n[it.x]++;
        end
        foreach (n[i]) if (n[i] < 60 || n[i] > 145) low++;    // 每个期望 100
        `CHECK(low, 0) `CHECK(it.y, 5)
        `DONE
    end
endmodule

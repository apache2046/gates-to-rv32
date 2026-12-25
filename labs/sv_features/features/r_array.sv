// @title 动态数组的约束：size 与 foreach
module tb;
    `include "check.svh"
    class burst;
        rand bit [7:0] d [];
        constraint c_n { d.size() inside {[2:5]}; }
        constraint c_d { foreach (d[i]) if (i > 0) d[i] > d[i-1]; }      // 递增
    endclass
    burst b;
    int bad = 0;
    int sizes [6] = '{0, 0, 0, 0, 0, 0};
    initial begin
        b = new;
        repeat (100) begin
            if (!b.randomize()) bad++;
            if (b.d.size() < 2 || b.d.size() > 5) bad++;
            else sizes[b.d.size()]++;
            for (int i = 1; i < b.d.size(); i++) if (b.d[i] <= b.d[i-1]) bad++;
        end
        `CHECK(bad, 0)
        `CHECK((sizes[2] > 0 && sizes[3] > 0 && sizes[4] > 0 && sizes[5] > 0), 1'b1)
        `DONE
    end
endmodule

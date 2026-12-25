// @title 对象的 srandom(种子)：同一个种子，同一串随机数
module tb;
    `include "check.svh"
    class item;
        rand bit [31:0] x;
        constraint c { x[1:0] == 0; }
    endclass
    item a, b;
    bit [31:0] first [5];
    int same = 0, repeated = 0;
    initial begin
        a = new; b = new;
        a.srandom(7);
        foreach (first[i]) begin void'(a.randomize()); first[i] = a.x; end
        void'(b.randomize());                        // 中间插进别的随机操作
        b.srandom(7);
        foreach (first[i]) begin
            void'(b.randomize());
            if (b.x == first[i]) same++;
            if (i > 0 && first[i] == first[i-1]) repeated++;
        end
        `CHECK(same, 5) `CHECK(repeated, 0)
        `DONE
    end
endmodule
